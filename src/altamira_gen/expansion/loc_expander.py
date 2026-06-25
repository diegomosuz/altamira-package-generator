"""Expansor de LOC: agrega sentencias COBOL funcionales al modelo semántico."""

from altamira_gen.generation.semantic_model import ProgramSemanticModel, WorkingStorageVar


class LocExpander:
    """Agrega variables WS y sentencias MOVE/ADD hasta alcanzar el objetivo de LOC.

    Cada bloque de expansión agrega:
    - 1 WorkingStorageVar de nivel 10 → 2 líneas en el COBOL renderizado.
    - 2 lógica_lines (MOVE ZERO + ADD 1) → 2 líneas COBOL.
    Total por bloque: 4 líneas de business_loc.

    Para ajustes finos (< 4 líneas):
    - Solo se agrega la variable (2 líneas) si needed == 2.
    - Solo se agrega 1 logic_line (1 línea) si needed == 1.
    """

    def expand(
        self,
        model: ProgramSemanticModel,
        current_loc: int,
        target_min: int,
    ) -> ProgramSemanticModel:
        """Expande el modelo para alcanzar al menos target_min de business_loc."""
        needed = target_min - current_loc
        if needed <= 0:
            return model

        # Índice de partida para nombres únicos (evita colisiones entre iteraciones)
        base_idx = sum(1 for v in model.working_storage if v.name.startswith("WS-EXP-"))

        paragraphs = [p for p in model.paragraphs if not p.error_handling]
        if not paragraphs and model.paragraphs:
            paragraphs = [model.paragraphs[0]]
        if not paragraphs:
            return model

        added = 0
        var_idx = base_idx
        para_idx = 0

        while added < needed:
            var_name = f"WS-EXP-{var_idx:03d}"
            # WS var: 2 LOC (declaración en 2 líneas)
            model.working_storage.append(
                WorkingStorageVar(level=10, name=var_name, pic="9(8)", value="ZERO")
            )
            added += 2

            para = paragraphs[para_idx % len(paragraphs)]
            if added <= needed:
                para.logic_lines.append(f"MOVE ZERO TO {var_name}")
                added += 1
            if added <= needed:
                para.logic_lines.append(f"ADD 1 TO {var_name}")
                added += 1

            var_idx += 1
            para_idx += 1

        return model
