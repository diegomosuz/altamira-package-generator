"""Expansor ciclomático: agrega bloques IF al modelo semántico."""

from altamira_gen.generation.semantic_model import ProgramSemanticModel, WorkingStorageVar


class CyclomaticExpander:
    """Agrega bloques IF-END-IF para incrementar la complejidad ciclomática.

    Cada bloque IF añade:
    - 1 WorkingStorageVar de nivel 10 (variable de condición) → 2 LOC.
    - 3 logic_lines: IF condition / MOVE 1 TO var / END-IF → 3 LOC y +1 ciclomática.
    Total por bloque: 5 LOC y +1 ciclomática.
    """

    def expand(
        self,
        model: ProgramSemanticModel,
        current_cyclomatic: int,
        target_min: int,
    ) -> ProgramSemanticModel:
        """Expande la ciclomática del modelo hasta target_min."""
        needed = target_min - current_cyclomatic
        if needed <= 0:
            return model

        base_idx = sum(1 for v in model.working_storage if v.name.startswith("WS-CYC-"))

        paragraphs = [p for p in model.paragraphs if not p.error_handling]
        if not paragraphs and model.paragraphs:
            paragraphs = [model.paragraphs[0]]
        if not paragraphs:
            return model

        for i in range(needed):
            var_name = f"WS-CYC-{base_idx + i:03d}"
            model.working_storage.append(
                WorkingStorageVar(level=10, name=var_name, pic="9(4)", value="ZERO")
            )
            para = paragraphs[i % len(paragraphs)]
            para.logic_lines.append(f"IF {var_name} EQUAL ZERO")
            para.logic_lines.append(f"    MOVE 1 TO {var_name}")
            para.logic_lines.append("END-IF")

        return model
