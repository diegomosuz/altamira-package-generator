"""Pruebas unitarias para cyclomatic_analyzer."""

from altamira_gen.metrics.cyclomatic_analyzer import cyclomatic


def _lines(text: str) -> list[str]:
    return text.splitlines()


def test_empty_program_is_one():
    assert cyclomatic([]) == 1


def test_base_complexity_no_decisions():
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROCEDURE DIVISION.",
        "           MOVE ZERO TO WS-X.",
        "           STOP RUN.",
    ]
    assert cyclomatic(lines) == 1


def test_single_if():
    lines = [
        "           IF WS-X EQUAL ZERO",
        "               MOVE 1 TO WS-X",
        "           END-IF.",
    ]
    assert cyclomatic(lines) == 2


def test_when_adds_one():
    lines = [
        "           EVALUATE WS-STATUS",
        "               WHEN '0' MOVE 'OK' TO WS-MSG",
        "           END-EVALUATE.",
    ]
    assert cyclomatic(lines) == 2


def test_until_adds_one():
    lines = ["           PERFORM UNTIL WS-EOF EQUAL 'Y'"]
    assert cyclomatic(lines) == 2


def test_varying_adds_one():
    lines = ["           PERFORM VARYING WS-IDX FROM 1 BY 1 UNTIL WS-IDX > 10"]
    # VARYING + UNTIL = +2
    assert cyclomatic(lines) == 3


def test_search_adds_one():
    lines = ["           SEARCH WS-TABLE"]
    assert cyclomatic(lines) == 2


def test_on_size_error():
    lines = ["           ADD A TO B ON SIZE ERROR PERFORM 8000-ERROR"]
    assert cyclomatic(lines) == 2


def test_invalid_key():
    lines = ["           READ FILE INTO WS-REC INVALID KEY PERFORM 8000-ERROR"]
    assert cyclomatic(lines) == 2


def test_at_end():
    lines = ["           READ FILE INTO WS-REC AT END MOVE 'Y' TO WS-EOF"]
    assert cyclomatic(lines) == 2


def test_comments_ignored():
    lines = [
        "      * IF this is a comment WHEN should be ignored",
        "           MOVE 1 TO WS-X.",
    ]
    assert cyclomatic(lines) == 1


def test_string_literal_not_counted():
    # IF inside a string literal should not count
    lines = [
        "           MOVE 'IF WHEN UNTIL' TO WS-MSG.",
    ]
    assert cyclomatic(lines) == 1


def test_combined_keywords():
    lines = [
        "           IF WS-X > 0",
        "               PERFORM UNTIL WS-Y EQUAL 0",
        "                   IF WS-Z EQUAL SPACES",
        "                   END-IF",
        "               END-PERFORM",
        "           END-IF.",
    ]
    # IF + UNTIL + IF = 3 → total 1+3=4
    assert cyclomatic(lines) == 4
