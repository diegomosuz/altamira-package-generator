"""Pruebas para modelos de validación."""



from altamira_gen.validation.models import (
    RepairAction,
    RepairResult,
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
)


def _make_issue(code: str, severity: ValidationSeverity) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.STRUCTURE,
        message=f"Issue {code}",
    )


def test_validation_issue_creation():
    issue = _make_issue("STRUCT-001", ValidationSeverity.ERROR)
    assert issue.code == "STRUCT-001"
    assert issue.severity == ValidationSeverity.ERROR
    assert issue.category == ValidationCategory.STRUCTURE


def test_validation_report_from_issues_error_count():
    issues = [
        _make_issue("STRUCT-001", ValidationSeverity.ERROR),
        _make_issue("NAME-001", ValidationSeverity.ERROR),
        _make_issue("COPY-002", ValidationSeverity.WARNING),
    ]
    report = ValidationReport.from_issues("run-1", "/ws", issues)
    assert report.has_errors
    assert report.error_count == 2
    assert report.warning_count == 1


def test_validation_report_no_errors():
    issues = [_make_issue("COPY-002", ValidationSeverity.WARNING)]
    report = ValidationReport.from_issues("run-1", "/ws", issues)
    assert not report.has_errors
    assert report.error_count == 0
    assert report.warning_count == 1


def test_validation_report_errors_method():
    issues = [
        _make_issue("STRUCT-001", ValidationSeverity.ERROR),
        _make_issue("WARN-001", ValidationSeverity.WARNING),
    ]
    report = ValidationReport.from_issues("run-1", "/ws", issues)
    assert len(report.errors()) == 1
    assert len(report.warnings()) == 1


def test_validation_report_errors_by_category():
    struct_err = ValidationIssue(
        code="STRUCT-001",
        severity=ValidationSeverity.ERROR,
        category=ValidationCategory.STRUCTURE,
        message="struct err",
    )
    cobol_err = ValidationIssue(
        code="COBOL-001",
        severity=ValidationSeverity.ERROR,
        category=ValidationCategory.COBOL_FORMAT,
        message="cobol err",
    )
    report = ValidationReport.from_issues("run-1", "/ws", [struct_err, cobol_err])
    assert len(report.errors_by_category(ValidationCategory.STRUCTURE)) == 1
    assert len(report.errors_by_category(ValidationCategory.COBOL_FORMAT)) == 1


def test_repair_action_is_not_semantic_by_default():
    action = RepairAction(
        issue_code="STRUCT-001",
        description="fix dir",
    )
    assert not action.is_semantic


def test_repair_result_fields():
    result = RepairResult(
        cycle=1,
        actions_attempted=3,
        actions_applied=2,
        actions_failed=1,
        files_modified=["a.cbl"],
        errors_remaining=0,
    )
    assert result.cycle == 1
    assert result.actions_failed == 1


def test_validation_context_run_id(tmp_path):
    from altamira_gen.domain.blueprint import (
        BusinessRule,
        PackageBlueprint,
        RuleAction,
        RuleCondition,
    )
    from altamira_gen.domain.models import ComplexityLevel
    from altamira_gen.registry.artifact_registry import ArtifactRegistry

    bp = PackageBlueprint(
        id="bp-1",
        run_id="run-42",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code="TST",
        rules=[
            BusinessRule(
                id="RN-001",
                name="R",
                condition=RuleCondition(expression="x>0"),
                action=RuleAction(description="ok"),
                priority=1,
            )
        ],
    )
    registry = ArtifactRegistry(bp)
    ctx = ValidationContext(
        workspace=tmp_path,
        run_dir=tmp_path,
        blueprint=bp,
        registry=registry,
    )
    assert ctx.run_id == "run-42"
