"""Pruebas unitarias para loc_analyzer."""

from altamira_gen.metrics.loc_analyzer import analyze_lines


def _lines(text: str) -> list[str]:
    return text.splitlines()


# ---------------------------------------------------------------------------
# physical_loc
# ---------------------------------------------------------------------------


def test_physical_loc_empty():
    phys, _, _ = analyze_lines([])
    assert phys == 0


def test_physical_loc_blank_lines_excluded():
    phys, _, _ = analyze_lines(["   ", "", "\t"])
    assert phys == 0


def test_physical_loc_counts_non_empty():
    phys, _, _ = analyze_lines(["       IDENTIFICATION DIVISION.", "       PROGRAM-ID. TEST."])
    assert phys == 2


# ---------------------------------------------------------------------------
# logical_loc: excluye comentarios (col 7 = * o /)
# ---------------------------------------------------------------------------


def test_logical_loc_excludes_asterisk_comment():
    lines = [
      "      * Este es un comentario",
      "       IDENTIFICATION DIVISION.",
    ]
    phys, logical, _ = analyze_lines(lines)
    assert phys == 2
    assert logical == 1


def test_logical_loc_excludes_slash_comment():
    lines = [
      "      / Comentario de salto de página",
      "       PROGRAM-ID. TEST.",
    ]
    _, logical, _ = analyze_lines(lines)
    assert logical == 1


def test_logical_loc_empty_col7_not_comment():
    # Línea con menos de 7 caracteres → no es comentario
    lines = ["  CODE"]
    _, logical, _ = analyze_lines(lines)
    assert logical == 1


# ---------------------------------------------------------------------------
# business_loc: excluye COPY y EXEC SQL INCLUDE
# ---------------------------------------------------------------------------


def test_business_loc_excludes_copy():
    lines = [
      "           COPY PREC001.",
      "           MOVE 1 TO WS-X.",
    ]
    _, _, biz = analyze_lines(lines)
    assert biz == 1


def test_business_loc_excludes_exec_sql_include():
    lines = [
      "           EXEC SQL INCLUDE DPRET001",
      "           END-EXEC.",
    ]
    _, _, biz = analyze_lines(lines)
    # END-EXEC counts as business LOC
    assert biz == 1


def test_business_loc_counts_normal_statements():
    lines = [
      "       IDENTIFICATION DIVISION.",
      "       PROGRAM-ID. TESTPROG.",
      "           MOVE ZERO TO WS-X.",
      "           ADD 1 TO WS-X.",
    ]
    _, _, biz = analyze_lines(lines)
    assert biz == 4


def test_business_loc_mixed_content():
    lines = [
      "      * comentario",
      "       WORKING-STORAGE SECTION.",
      "           COPY PREC001.",
      "           EXEC SQL INCLUDE DPRET001",
      "           MOVE 1 TO WS-FIELD.",
    ]
    _, _, biz = analyze_lines(lines)
    # Solo: WORKING-STORAGE SECTION + MOVE 1 TO WS-FIELD = 2
    assert biz == 2
