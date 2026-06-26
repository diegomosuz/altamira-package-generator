"""Pruebas para SqlValidator y DdlSnapshotValidator."""

from pathlib import Path

from altamira_gen.validation.sql_validator import DdlSnapshotValidator, SqlValidator


def _append_to_cobol(ws: Path, lines: list[str]) -> None:
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(content + "\n" + "\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# SqlValidator
# ---------------------------------------------------------------------------


def test_sql_known_table_no_issue(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(
        ws,
        [
            "           EXEC SQL",
            "               SELECT ID FROM TSTTAB1",
            "           END-EXEC.",
        ],
    )
    issues = SqlValidator().validate(full_workspace)
    sql001 = [i for i in issues if i.code == "SQL-001"]
    assert sql001 == []


def test_sql_unknown_table_is_error(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(
        ws,
        [
            "           EXEC SQL",
            "               SELECT ID FROM UNKNOWN_TABLE",
            "           END-EXEC.",
        ],
    )
    issues = SqlValidator().validate(full_workspace)
    assert any(i.code == "SQL-001" for i in issues)


def test_sql_no_sql_in_program(full_workspace):
    issues = SqlValidator().validate(full_workspace)
    assert not any(i.code == "SQL-001" for i in issues)


# ---------------------------------------------------------------------------
# DdlSnapshotValidator
# ---------------------------------------------------------------------------


def test_ddl_exists_no_issue(full_workspace):
    issues = DdlSnapshotValidator().validate(full_workspace)
    ddl001 = [i for i in issues if i.code == "DDL-001"]
    assert ddl001 == []


def test_missing_ddl_is_error(full_workspace):
    ws = full_workspace.workspace
    (ws / "02-parametria" / "ddl" / "TSTTAB1.sql").unlink()
    issues = DdlSnapshotValidator().validate(full_workspace)
    assert any(i.code == "DDL-001" for i in issues)


def test_csv_column_mismatch_is_warning(full_workspace):
    ws = full_workspace.workspace
    # CSV con columna que no existe en DDL
    (ws / "02-parametria" / "snapshots" / "TSTTAB1.csv").write_text(
        "ID,NOMBRE,EXTRA_COL\n1,Test,extra\n", encoding="utf-8"
    )
    issues = DdlSnapshotValidator().validate(full_workspace)
    assert any(i.code == "DDL-002" for i in issues)
