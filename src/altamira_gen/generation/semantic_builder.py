"""Construye ProgramSemanticModel desde fixture JSON o vía LLM."""

import json
import logging
from pathlib import Path

from altamira_gen.domain.blueprint import ProgramBlueprint
from altamira_gen.generation.semantic_model import (
    LinkageVar,
    ParagraphSpec,
    ProgramSemanticModel,
    SqlStatement,
    WorkingStorageVar,
)
from altamira_gen.registry.artifact_registry import ArtifactRegistry

log = logging.getLogger(__name__)

# Nombre del campo estándar para código de retorno
_WS_RETURN_CODE = WorkingStorageVar(
    level=5, name="WS-RETURN-CODE", pic="S9(4) COMP", value="ZEROS"
)
_WS_SQLCODE = WorkingStorageVar(level=5, name="WS-SQLCODE-SAVE", pic="S9(9) COMP", value="ZEROS")


class SemanticBuildError(Exception):
    """Error al construir el modelo semántico."""


class SemanticModelBuilder:
    """Construye ProgramSemanticModel para cada programa del blueprint.

    Modo fixture: carga desde directorio de JSONs pre-definidos.
    Modo LLM: pendiente (Fase 6).
    """

    def __init__(
        self,
        registry: ArtifactRegistry,
        fixture_dir: Path | None = None,
    ) -> None:
        self._registry = registry
        self._fixture_dir = fixture_dir

    def build(self, program_id: str) -> ProgramSemanticModel:
        """Construye el modelo semántico para un programa."""
        if self._fixture_dir is not None:
            return self._load_from_fixture(program_id)
        return self._build_deterministic(program_id)

    def build_all(self) -> list[ProgramSemanticModel]:
        return [self.build(e.logical_id) for e in self._registry.all_programs()]

    # ------------------------------------------------------------------
    # Modo fixture
    # ------------------------------------------------------------------

    def _load_from_fixture(self, program_id: str) -> ProgramSemanticModel:
        assert self._fixture_dir is not None
        fixture_path = self._fixture_dir / f"{program_id}.json"
        if not fixture_path.exists():
            log.warning("Fixture no encontrado para %s; usando modo determinístico", program_id)
            return self._build_deterministic(program_id)
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        return ProgramSemanticModel.model_validate(data)

    # ------------------------------------------------------------------
    # Modo determinístico (sin LLM)
    # ------------------------------------------------------------------

    def _build_deterministic(self, program_id: str) -> ProgramSemanticModel:
        entry = self._registry.get_program(program_id)
        pgm_bp = self._registry.program_blueprint(program_id)

        copybooks = [
            self._registry.get_copybook(cb_id).physical_name for cb_id in pgm_bp.copybook_ids
        ]
        dclgens = [
            self._registry.dclgen_for_table(t_id).physical_name for t_id in pgm_bp.table_ids
        ]
        tables_accessed = [
            self._registry.get_table(t_id).physical_name for t_id in pgm_bp.table_ids
        ]

        ws_vars = [_WS_RETURN_CODE, _WS_SQLCODE]
        linkage_vars: list[LinkageVar] = []
        if pgm_bp.program_type.value == "SUBROUTINE":
            linkage_vars = [
                LinkageVar(level=1, name="LS-INPUT-AREA"),
                LinkageVar(level=5, name="LS-INPUT-KEY", pic="X(10)"),
                LinkageVar(level=1, name="LS-OUTPUT-AREA"),
                LinkageVar(level=5, name="LS-OUTPUT-CODE", pic="S9(4) COMP"),
                LinkageVar(level=5, name="LS-OUTPUT-MSG", pic="X(80)"),
            ]

        paragraphs = self._build_paragraphs(pgm_bp, tables_accessed)

        return ProgramSemanticModel(
            program_id=program_id,
            physical_name=entry.physical_name,
            program_type=pgm_bp.program_type.value,
            description=pgm_bp.description or f"Programa {pgm_bp.physical_name}",
            working_storage=ws_vars,
            linkage_section=linkage_vars,
            copybooks=copybooks,
            dclgens=dclgens,
            paragraphs=paragraphs,
            target_loc=pgm_bp.target_loc,
            target_cyclomatic=pgm_bp.target_cyclomatic,
            target_coupling=pgm_bp.target_coupling,
            calls_external=list(pgm_bp.calls_external),
            tables_accessed=tables_accessed,
        )

    def _build_paragraphs(
        self, pgm_bp: ProgramBlueprint, tables_accessed: list[str]
    ) -> list[ParagraphSpec]:
        paras: list[ParagraphSpec] = []

        paras.append(
            ParagraphSpec(
                name="0000-INICIO",
                description="Inicialización del programa",
                logic_lines=[
                    "MOVE ZEROS TO WS-RETURN-CODE",
                    "MOVE ZEROS TO WS-SQLCODE-SAVE",
                    "PERFORM 1000-PROCESO",
                    "PERFORM 9000-FIN",
                ],
            )
        )

        sql_stmts: list[SqlStatement] = []
        for i, tbl_name in enumerate(tables_accessed, start=1):
            sql_stmts.append(
                SqlStatement(
                    label=f"SQL-SEL-{i:03}",
                    statement=(
                        f"SELECT * FROM {tbl_name} "
                        f"WHERE CLAVE-ID = :WS-CLAVE-ID"
                    ),
                    host_vars=["WS-CLAVE-ID"],
                    table_name=tbl_name,
                    sql_type="SELECT",
                )
            )

        rule_ids = list(pgm_bp.rule_ids[:3]) if pgm_bp.rule_ids else []
        paras.append(
            ParagraphSpec(
                name="1000-PROCESO",
                description="Lógica principal de negocio",
                calls_internal=list(pgm_bp.calls_internal),
                calls_external=list(pgm_bp.calls_external),
                sql_statements=sql_stmts,
                rule_ids=rule_ids,
                conditions=[
                    "IF WS-RETURN-CODE NOT EQUAL ZEROS",
                    "    PERFORM 8000-ERROR",
                    "END-IF",
                ],
                error_handling=bool(tables_accessed),
            )
        )

        if pgm_bp.calls_internal:
            for call in pgm_bp.calls_internal:
                paras.append(
                    ParagraphSpec(
                        name=f"2000-CALL-{call[:6]}",
                        description=f"Invocación a {call}",
                        calls_internal=[call],
                        logic_lines=[f"CALL '{call}' USING LS-INPUT-AREA LS-OUTPUT-AREA"],
                    )
                )

        paras.append(
            ParagraphSpec(
                name="8000-ERROR",
                description="Manejo centralizado de errores",
                error_handling=True,
                logic_lines=[
                    "MOVE SQLCODE TO WS-SQLCODE-SAVE",
                    "IF WS-RETURN-CODE EQUAL ZEROS",
                    "    MOVE 8 TO WS-RETURN-CODE",
                    "END-IF",
                ],
            )
        )

        paras.append(
            ParagraphSpec(
                name="9000-FIN",
                description="Finalización del programa",
                logic_lines=[
                    "MOVE WS-RETURN-CODE TO RETURN-CODE",
                    "STOP RUN",
                ],
            )
        )

        return paras
