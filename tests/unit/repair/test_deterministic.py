"""Pruebas para reparaciones determinísticas."""



from altamira_gen.repair.deterministic import (
    apply_deterministic_repairs,
    plan_deterministic_repairs,
)
from altamira_gen.validation.models import (
    RepairAction,
    ValidationCategory,
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
)


def _report_with(codes: list[str]) -> ValidationReport:
    issues = [
        ValidationIssue(
            code=code,
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.STRUCTURE,
            message=f"Issue {code}",
            file=f"test/{code}.cbl",
        )
        for code in codes
    ]
    return ValidationReport.from_issues("run-1", "/ws", issues)


def test_plan_deterministic_only_known_codes():
    report = _report_with(["STRUCT-001", "TRACE-001", "COBOL-001"])
    actions = plan_deterministic_repairs(report)
    action_codes = {a.issue_code for a in actions}
    assert "STRUCT-001" in action_codes
    assert "COBOL-001" in action_codes
    assert "TRACE-001" not in action_codes


def test_plan_deduplicates_same_file():
    issues = [
        ValidationIssue(
            code="COBOL-001",
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.COBOL_FORMAT,
            message="line too long",
            file="01-codigo/cobol/TSTP001.cbl",
        ),
        ValidationIssue(
            code="COBOL-001",
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.COBOL_FORMAT,
            message="line too long 2",
            file="01-codigo/cobol/TSTP001.cbl",
        ),
    ]
    report = ValidationReport.from_issues("run-1", "/ws", issues)
    actions = plan_deterministic_repairs(report)
    cobol001 = [a for a in actions if a.issue_code == "COBOL-001"]
    assert len(cobol001) == 1


def test_fix_missing_dir(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()

    action = RepairAction(
        issue_code="STRUCT-001",
        description="crear directorio",
    )
    apply_deterministic_repairs([action], ws, registry)
    assert (ws / "01-codigo" / "cobol").is_dir()


def test_fix_cobol_truncates_long_lines(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True)
    long_line = "       " + "A" * 70  # 77 chars total
    cobol_path.write_text(
        "       IDENTIFICATION DIVISION.\n" + long_line + "\n",
        encoding="utf-8",
    )

    action = RepairAction(
        issue_code="COBOL-001",
        file="01-codigo/cobol/TSTP001.cbl",
        description="truncar",
    )
    apply_deterministic_repairs([action], ws, registry)
    result = cobol_path.read_text(encoding="utf-8")
    for line in result.splitlines():
        assert len(line) <= 72


def test_fix_cobol_removes_tabs(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True)
    cobol_path.write_text(
        "       IDENTIFICATION DIVISION.\n\tMOVE 1 TO WS-X.\n",
        encoding="utf-8",
    )
    action = RepairAction(
        issue_code="COBOL-003",
        file="01-codigo/cobol/TSTP001.cbl",
        description="tabs",
    )
    apply_deterministic_repairs([action], ws, registry)
    result = cobol_path.read_text(encoding="utf-8")
    assert "\t" not in result


def test_fix_cobol_removes_placeholders(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True)
    cobol_path.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       MOVE {{ valor }} TO WS-X.\n",
        encoding="utf-8",
    )
    action = RepairAction(
        issue_code="COBOL-004",
        file="01-codigo/cobol/TSTP001.cbl",
        description="placeholder",
    )
    apply_deterministic_repairs([action], ws, registry)
    result = cobol_path.read_text(encoding="utf-8")
    assert "{{" not in result


def test_fix_xml_placeholder(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    xml_path = ws / "03-repositorio" / "some.xml"
    xml_path.parent.mkdir(parents=True)
    xml_path.write_text(
        '<?xml version="1.0"?>\n<root>{{ value }}</root>\n',
        encoding="utf-8",
    )
    action = RepairAction(
        issue_code="XML-003",
        file="03-repositorio/some.xml",
        description="placeholder",
    )
    apply_deterministic_repairs([action], ws, registry)
    result = xml_path.read_text(encoding="utf-8")
    assert "{{" not in result
