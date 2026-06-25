"""Analizador de LOC (líneas de código) desde archivos COBOL en formato fijo."""


def analyze_lines(lines: list[str]) -> tuple[int, int, int]:
    """Retorna (physical_loc, logical_loc, business_loc) para una lista de líneas COBOL.

    - physical_loc : líneas no vacías.
    - logical_loc  : physical_loc menos líneas de comentario (col 7 = '*' o '/').
    - business_loc : logical_loc menos COPY y EXEC SQL INCLUDE.
    """
    phys = logical = biz = 0
    for line in lines:
        if not line.strip():
            continue
        phys += 1
        # Comentario COBOL: indicador en columna 7 (índice 6)
        if len(line) > 6 and line[6] in ("*", "/"):
            continue
        logical += 1
        # Excluir COPY y EXEC SQL INCLUDE de business LOC
        content = line[7:].lstrip().upper() if len(line) > 7 else ""
        if content.startswith("COPY ") or content.startswith("EXEC SQL INCLUDE"):
            continue
        biz += 1
    return phys, logical, biz
