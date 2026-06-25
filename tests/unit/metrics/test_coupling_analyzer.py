"""Pruebas unitarias para coupling_analyzer."""

from altamira_gen.metrics.coupling_analyzer import coupling


def test_empty_program_zero_coupling():
    count, targets = coupling([], frozenset())
    assert count == 0
    assert len(targets) == 0


def test_call_literal_detected():
    lines = ["           CALL 'ALTAUDIT'"]
    count, targets = coupling(lines)
    assert count == 1
    assert "ALTAUDIT" in targets


def test_same_call_twice_counts_once():
    lines = [
        "           CALL 'ALTAUDIT'",
        "           CALL 'ALTAUDIT'",
    ]
    count, _ = coupling(lines)
    assert count == 1


def test_two_different_calls():
    lines = [
        "           CALL 'PREP001'",
        "           CALL 'PREP002'",
    ]
    count, targets = coupling(lines)
    assert count == 2
    assert "PREP001" in targets
    assert "PREP002" in targets


def test_db2_table_in_exec_sql():
    lines = [
        "           EXEC SQL",
        "               SELECT * FROM PRET001",
        "           END-EXEC.",
    ]
    count, targets = coupling(lines, frozenset(["PRET001"]))
    assert count == 1
    assert "PRET001" in targets


def test_table_outside_exec_sql_not_counted():
    lines = [
        "           MOVE PRET001-ID TO WS-ID.",
    ]
    count, _ = coupling(lines, frozenset(["PRET001"]))
    assert count == 0


def test_comment_line_ignored():
    lines = [
        "      * CALL 'SHOULD-NOT-COUNT'",
        "           CALL 'REAL-PROG'",
    ]
    count, targets = coupling(lines)
    assert count == 1
    assert "REAL-PROG" in targets


def test_call_and_table_combined():
    lines = [
        "           CALL 'SUBPROG'",
        "           EXEC SQL",
        "               SELECT COUNT(*) FROM PRET001",
        "           END-EXEC.",
    ]
    count, targets = coupling(lines, frozenset(["PRET001"]))
    assert count == 2
    assert "SUBPROG" in targets
    assert "PRET001" in targets
