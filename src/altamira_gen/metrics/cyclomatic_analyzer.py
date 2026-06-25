"""Analizador de complejidad ciclomática desde COBOL en formato fijo."""

import re

# (?<!-) evita falsos positivos en END-IF, END-EVALUATE, etc.
_SINGLE_KEYWORDS = re.compile(r"(?<!-)\b(IF|WHEN|UNTIL|VARYING|SEARCH)\b", re.IGNORECASE)
_MULTI_KEYWORDS = re.compile(
    r"\b(ON\s+SIZE\s+ERROR|INVALID\s+KEY|AT\s+END)\b", re.IGNORECASE
)
_QUOTED_LITERAL = re.compile(r"'[^']*'")


def cyclomatic(lines: list[str]) -> int:
    """Complejidad ciclomática de un programa COBOL.

    Formula: 1 + count(IF + WHEN + UNTIL + VARYING + SEARCH +
                        ON SIZE ERROR + INVALID KEY + AT END)

    Excluye comentarios (col 7 = '*' o '/') y literales entre comillas simples.
    """
    count = 1
    for line in lines:
        if not line.strip():
            continue
        if len(line) > 6 and line[6] in ("*", "/"):
            continue
        # Contenido en área de código (cols 8–72, índices 7–71)
        content = line[7:72] if len(line) > 7 else ""
        # Eliminar literales para evitar falsos positivos
        clean = _QUOTED_LITERAL.sub("", content)
        count += len(_SINGLE_KEYWORDS.findall(clean))
        count += len(_MULTI_KEYWORDS.findall(clean))
    return count
