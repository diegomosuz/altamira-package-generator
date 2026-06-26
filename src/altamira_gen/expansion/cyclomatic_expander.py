"""Expansor ciclomático: agrega bloques IF al modelo semántico.

Solo actúa cuando la ciclomática está por debajo del mínimo del perfil.
Respeta el máximo del perfil mediante un presupuesto (budget) explícito.
"""

from altamira_gen.generation.semantic_model import ProgramSemanticModel, WorkingStorageVar


class CyclomaticExpander:
    """Agrega bloques IF-END-IF para incrementar la complejidad ciclomática.

    Cada bloque IF añade:
    - 1 WorkingStorageVar de nivel 10 (variable de condición).
    - 3 logic_lines: IF condition / MOVE 1 TO var / END-IF → +1 ciclomática.

    Solo se ejecuta cuando current_cyclomatic < target_min.
    Nunca supera target_max (presupuesto explícito).
    """

    def expand(
        self,
        model: ProgramSemanticModel,
        current_cyclomatic: int,
        target_min: int,
        target_max: int = 9999,
    ) -> ProgramSemanticModel:
        """Expande la ciclomática hasta target_min sin superar target_max.

        Si current_cyclomatic >= target_min (ya en rango o ABOVE), no hace nada.
        """
        needed = target_min - current_cyclomatic
        if needed <= 0:
            # Ya en rango o por encima — no expandir
            return model

        # Presupuesto: no superar target_max
        budget = max(0, target_max - current_cyclomatic)
        if budget <= 0:
            return model
        needed = min(needed, budget)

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
