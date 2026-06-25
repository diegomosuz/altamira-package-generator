"""Analizador de acoplamiento desde COBOL en formato fijo.

Detecta destinos únicos de:
- CALL 'nombre-literal'
- Nombres de tabla DB2 del registro dentro de bloques EXEC SQL
"""

import re

_CALL_LITERAL = re.compile(r"\bCALL\s+'([A-Z0-9#@$-]{1,30})'", re.IGNORECASE)


def coupling(
    lines: list[str],
    registry_table_names: frozenset[str] | None = None,
) -> tuple[int, frozenset[str]]:
    """Retorna (count, frozenset[targets]).

    - count   : número de destinos únicos de acoplamiento.
    - targets : conjunto de nombres de destino detectados (en mayúsculas).

    Parámetros:
    - lines                : líneas del archivo COBOL.
    - registry_table_names : nombres físicos de tablas del registro (mayúsculas).
    """
    targets: set[str] = set()
    in_exec_sql = False
    table_names: frozenset[str] = registry_table_names or frozenset()

    for line in lines:
        if not line.strip():
            continue
        if len(line) > 6 and line[6] in ("*", "/"):
            continue
        content = line[7:72] if len(line) > 7 else ""
        upper = content.upper()

        if "EXEC SQL" in upper:
            in_exec_sql = True

        # CALL literales
        for m in _CALL_LITERAL.finditer(content):
            targets.add(m.group(1).upper())

        # Tablas DB2 dentro de bloques EXEC SQL
        if in_exec_sql:
            for table in table_names:
                tu = table.upper()
                # Verificar que sea una palabra completa (no subconjunto de otro token)
                if re.search(
                    r"(?<![A-Z0-9#@$_])" + re.escape(tu) + r"(?![A-Z0-9#@$_])",
                    upper,
                ):
                    targets.add(tu)

        if "END-EXEC" in upper:
            in_exec_sql = False

    return len(targets), frozenset(targets)
