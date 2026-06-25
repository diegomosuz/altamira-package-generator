"""Expansor de acoplamiento: agrega CALL y sentencias SQL al modelo semántico.

Solo puede referenciar programas y tablas del ArtifactRegistry.
No puede inventar destinos que no existan en el registro.
"""

from altamira_gen.generation.semantic_model import (
    ProgramSemanticModel,
    SqlStatement,
    WorkingStorageVar,
)
from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.registry.artifact_registry import ArtifactRegistry


class CouplingExpander:
    """Agrega CALL literales y SELECT SQL para incrementar el acoplamiento único."""

    def __init__(self, registry: ArtifactRegistry) -> None:
        self._registry = registry

    def expand(
        self,
        model: ProgramSemanticModel,
        program_id: str,
        current_coupling: int,
        target_min: int,
    ) -> ProgramSemanticModel:
        """Expande el acoplamiento del modelo hasta target_min destinos únicos."""
        needed = target_min - current_coupling
        if needed <= 0:
            return model

        # Destinos existentes en el modelo (en mayúsculas)
        existing: set[str] = set()
        for para in model.paragraphs:
            for call in para.calls_internal:
                existing.add(call.upper())
            for call in para.calls_external:
                existing.add(call.upper())
            for sql in para.sql_statements:
                if sql.table_name:
                    existing.add(sql.table_name.upper())
        for tbl in model.tables_accessed:
            existing.add(tbl.upper())

        # Candidatos: programas en el registro distintos del propio programa
        candidate_programs = [
            e.physical_name.upper()
            for e in self._registry.all_of_type(ArtifactType.PROGRAM)
            if e.logical_id != program_id
            and e.physical_name.upper() not in existing
        ]

        # Candidatos: tablas en el registro no accedidas aún
        candidate_tables = [
            tbl.physical_name.upper()
            for sys in self._registry.blueprint.systems
            for tbl in sys.tables
            if tbl.physical_name.upper() not in existing
        ]

        added = 0
        paras = [p for p in model.paragraphs if not p.error_handling]
        if not paras and model.paragraphs:
            paras = [model.paragraphs[0]]
        if not paras:
            return model

        # Añadir CALL a programas del registro (no inventados)
        for prog_name in candidate_programs:
            if added >= needed:
                break
            paras[0].calls_external.append(prog_name)
            existing.add(prog_name)
            added += 1

        # Añadir SQL SELECT para tablas del registro no accedidas aún
        base_idx = sum(
            1 for v in model.working_storage if v.name.startswith("WS-CUP-")
        )
        sql_idx = base_idx
        for table_name in candidate_tables:
            if added >= needed:
                break
            wv_name = f"WS-CUP-{sql_idx:03d}"
            model.working_storage.append(
                WorkingStorageVar(level=10, name=wv_name, pic="S9(9) COMP", value="ZERO")
            )
            paras[0].sql_statements.append(
                SqlStatement(
                    label=f"SQL-CUP-{sql_idx:03d}",
                    statement=f"SELECT COUNT(*) INTO :{wv_name} FROM {table_name}",
                    table_name=table_name,
                    sql_type="SELECT",
                )
            )
            model.tables_accessed.append(table_name)
            existing.add(table_name)
            added += 1
            sql_idx += 1

        return model
