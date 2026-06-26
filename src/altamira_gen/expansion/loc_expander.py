"""Expansor de LOC: agrega bloques de procesamiento COBOL semánticos al modelo.

Todos los bloques usan instrucciones secuenciales no ramificadas:
MOVE, COMPUTE, ADD, SUBTRACT, MULTIPLY, INITIALIZE.
No se usa IF, EVALUATE, PERFORM UNTIL, PERFORM VARYING, SEARCH,
AT END, INVALID KEY ni ON SIZE ERROR.
"""

from altamira_gen.generation.semantic_model import ProgramSemanticModel, WorkingStorageVar

# Líneas de lógica de negocio por bloque de expansión (sin contar WS vars)
_LOGIC_PER_BLOCK = 8

# Líneas WS por bloque: 2 variables × 2 líneas cada una (nombre + PIC clause)
_WS_PER_BLOCK = 4

# Total LOC por bloque completo
_LOC_PER_BLOCK = _WS_PER_BLOCK + _LOGIC_PER_BLOCK  # 12

# Plantillas de bloques no ramificados — 3 variantes para evitar repetición literal.
# {imp} y {acc} se sustituyen por los nombres reales de las WS-vars del bloque.
_BLOCK_TEMPLATES: list[list[str]] = [
    # Tipo A: acumulación aritmética progresiva
    [
        "MOVE ZERO TO {imp}",
        "COMPUTE {imp} = {imp} + 100",
        "ADD 1 TO {imp}",
        "ADD {imp} TO {acc}",
        "SUBTRACT 1 FROM {acc}",
        "COMPUTE {acc} = {acc} * 2",
        "MOVE {acc} TO {imp}",
        "COMPUTE {imp} = {imp} + 1",
    ],
    # Tipo B: inicialización y cadena de cómputo
    [
        "INITIALIZE {acc}",
        "COMPUTE {acc} = {acc} + 200",
        "ADD {acc} TO {imp}",
        "SUBTRACT {acc} FROM {imp}",
        "ADD 200 TO {acc}",
        "ADD {imp} TO {acc}",
        "SUBTRACT 200 FROM {acc}",
        "MOVE {imp} TO {acc}",
    ],
    # Tipo C: transformación bidireccional
    [
        "MOVE ZERO TO {acc}",
        "COMPUTE {imp} = {imp} + {acc}",
        "ADD 1 TO {acc}",
        "ADD {acc} TO {imp}",
        "COMPUTE {imp} = {imp} - {acc}",
        "ADD {acc} TO {imp}",
        "SUBTRACT 1 FROM {acc}",
        "COMPUTE {acc} = {acc} + {imp}",
    ],
]


class LocExpander:
    """Agrega bloques de procesamiento secuenciales hasta alcanzar el objetivo de LOC.

    Cada bloque de expansión agrega:
    - 2 WorkingStorageVar (importe + acumulador): 4 LOC (2 líneas físicas por var).
    - 8 líneas de lógica sin ramificación: 8 LOC.
    Total por bloque: 12 líneas de business_loc.

    No genera sentencias IF, EVALUATE, PERFORM UNTIL/VARYING, SEARCH,
    AT END, INVALID KEY ni ON SIZE ERROR, por lo que no incrementa la
    complejidad ciclomática.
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
            idx = f"{var_idx:03d}"
            imp_name = f"WS-EXP-IMP-{idx}"
            acc_name = f"WS-EXP-ACC-{idx}"

            # 2 WS variables (4 LOC: cada var renderiza como 2 líneas — nombre + PIC)
            model.working_storage.append(
                WorkingStorageVar(level=10, name=imp_name, pic="9(13)V99", value="ZERO")
            )
            added += 2
            model.working_storage.append(
                WorkingStorageVar(level=10, name=acc_name, pic="9(13)V99", value="ZERO")
            )
            added += 2

            # 8 líneas de lógica sin ramificación
            template = _BLOCK_TEMPLATES[var_idx % len(_BLOCK_TEMPLATES)]
            logic = [line.format(imp=imp_name, acc=acc_name) for line in template]

            para = paragraphs[para_idx % len(paragraphs)]
            for line in logic:
                if added < needed:
                    para.logic_lines.append(line)
                    added += 1

            var_idx += 1
            para_idx += 1

        return model
