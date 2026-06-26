"""Pruebas para CobolFormatValidator."""

from pathlib import Path

from altamira_gen.validation.cobol_format import CobolFormatValidator
from altamira_gen.validation.models import ValidationSeverity


def _write_cobol(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def test_valid_cobol_no_issues(full_workspace):
    issues = CobolFormatValidator().validate(full_workspace)
    errors = [i for i in issues if i.severity == ValidationSeverity.ERROR]
    assert errors == []


def test_line_too_long(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    # Agregar una línea de 80 caracteres
    long_line = "       " + "A" * 66  # total 73 chars
    cobol.write_text(content + "\n" + long_line, encoding="utf-8")
    issues = CobolFormatValidator().validate(full_workspace)
    assert any(i.code == "COBOL-001" for i in issues)


def test_missing_division_error(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    # Escribir COBOL sin PROCEDURE DIVISION
    _write_cobol(
        cobol,
        [
            "       IDENTIFICATION DIVISION.",
            "       PROGRAM-ID. ARPTST001.",
            "       DATA DIVISION.",
            "       WORKING-STORAGE SECTION.",
            "       01  WS-X PIC 9(4).",
        ],
    )
    issues = CobolFormatValidator().validate(full_workspace)
    assert any(i.code == "COBOL-002" for i in issues)


def test_tab_is_warning(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(content + "\n\t    MOVE 1 TO WS-X.", encoding="utf-8")
    issues = CobolFormatValidator().validate(full_workspace)
    assert any(i.code == "COBOL-003" for i in issues)


def test_placeholder_error(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(content + "\n       MOVE {{ valor }} TO WS-X.", encoding="utf-8")
    issues = CobolFormatValidator().validate(full_workspace)
    assert any(i.code == "COBOL-004" for i in issues)


def test_missing_file_skipped(ctx):
    # El programa no existe → StructureValidator reportará, CobolFormat no
    issues = CobolFormatValidator().validate(ctx)
    # No debe haber COBOL errors cuando el archivo no existe (ya lo reporta STRUCT-002)
    cobol_errs = [i for i in issues if i.code.startswith("COBOL-")]
    assert cobol_errs == [] or all(i.code == "COBOL-000" for i in cobol_errs)
