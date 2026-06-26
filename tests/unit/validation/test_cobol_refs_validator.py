"""Pruebas para CopyReferenceValidator y CallReferenceValidator."""

from pathlib import Path

from altamira_gen.validation.cobol_refs import CallReferenceValidator, CopyReferenceValidator
from altamira_gen.validation.models import ValidationSeverity


def _append_to_cobol(ws: Path, line: str) -> None:
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    content = cobol.read_text(encoding="utf-8")
    cobol.write_text(content + "\n" + line, encoding="utf-8")


# ---------------------------------------------------------------------------
# CopyReferenceValidator
# ---------------------------------------------------------------------------


def test_copy_valid_no_issues(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "           COPY ARCTST001.")
    issues = CopyReferenceValidator().validate(full_workspace)
    copy001 = [i for i in issues if i.code == "COPY-001"]
    assert copy001 == []


def test_copy_unknown_is_error(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "           COPY UNKNOWN1.")
    issues = CopyReferenceValidator().validate(full_workspace)
    assert any(i.code == "COPY-001" for i in issues)


def test_orphan_copybook_is_warning(full_workspace):
    # ARCTST001 está registrado pero no COPYado
    issues = CopyReferenceValidator().validate(full_workspace)
    orphan = [
        i
        for i in issues
        if i.code == "COPY-002"
        and i.severity == ValidationSeverity.WARNING
    ]
    assert len(orphan) >= 1


def test_copy_in_comment_not_detected(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "      * COPY NOTREAL.")
    issues = CopyReferenceValidator().validate(full_workspace)
    copy001 = [i for i in issues if i.code == "COPY-001"]
    assert copy001 == []


# ---------------------------------------------------------------------------
# CallReferenceValidator
# ---------------------------------------------------------------------------


def test_call_known_no_issue(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "           CALL 'ALTAUDIT' USING WS-X.")
    issues = CallReferenceValidator().validate(full_workspace)
    call001 = [i for i in issues if i.code == "CALL-001"]
    assert call001 == []


def test_call_internal_program_no_issue(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "           CALL 'ARPTST001' USING WS-X.")
    issues = CallReferenceValidator().validate(full_workspace)
    call001 = [i for i in issues if i.code == "CALL-001"]
    assert call001 == []


def test_call_unknown_is_warning(full_workspace):
    ws = full_workspace.workspace
    _append_to_cobol(ws, "           CALL 'UNKNWPGM' USING WS-X.")
    issues = CallReferenceValidator().validate(full_workspace)
    assert any(i.code == "CALL-001" for i in issues)
