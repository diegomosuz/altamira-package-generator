"""Pruebas para ValidationSuite."""



from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)
from altamira_gen.validation.suite import ValidationSuite


class _AlwaysPassValidator:
    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return []


class _AlwaysErrorValidator:
    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return [
            ValidationIssue(
                code="TEST-001",
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STRUCTURE,
                message="Test error",
            )
        ]


class _AlwaysWarningValidator:
    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return [
            ValidationIssue(
                code="TEST-002",
                severity=ValidationSeverity.WARNING,
                category=ValidationCategory.NAMING,
                message="Test warning",
            )
        ]


class _ThrowingValidator:
    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        raise RuntimeError("Unexpected error in validator")


def test_suite_pass_no_issues(full_workspace):
    suite = ValidationSuite(validators=[_AlwaysPassValidator()])
    report = suite.run(full_workspace)
    assert not report.has_errors
    assert report.error_count == 0


def test_suite_error_aggregated(full_workspace):
    suite = ValidationSuite(validators=[_AlwaysErrorValidator()])
    report = suite.run(full_workspace)
    assert report.has_errors
    assert report.error_count == 1


def test_suite_warning_not_error(full_workspace):
    suite = ValidationSuite(validators=[_AlwaysWarningValidator()])
    report = suite.run(full_workspace)
    assert not report.has_errors
    assert report.warning_count == 1


def test_suite_multiple_validators(full_workspace):
    suite = ValidationSuite(
        validators=[_AlwaysErrorValidator(), _AlwaysWarningValidator()]
    )
    report = suite.run(full_workspace)
    assert report.error_count == 1
    assert report.warning_count == 1


def test_suite_failing_validator_does_not_crash(full_workspace):
    suite = ValidationSuite(validators=[_ThrowingValidator(), _AlwaysPassValidator()])
    # No debe propagar la excepción
    report = suite.run(full_workspace)
    # El error interno se reporta como SUITE-999
    assert any(i.code == "SUITE-999" for i in report.issues)


def test_suite_cycle_recorded(full_workspace):
    suite = ValidationSuite(validators=[_AlwaysPassValidator()])
    report = suite.run(full_workspace, cycle=2)
    assert report.cycle == 2


def test_suite_save_and_load_report(full_workspace, tmp_path):
    suite = ValidationSuite(validators=[_AlwaysErrorValidator()])
    report = suite.run(full_workspace)
    path = tmp_path / "report.json"
    suite.save_report(report, path)
    loaded = suite.load_report(path)
    assert loaded.error_count == report.error_count
    assert loaded.has_errors == report.has_errors


def test_suite_run_id_in_report(full_workspace):
    suite = ValidationSuite(validators=[_AlwaysPassValidator()])
    report = suite.run(full_workspace)
    assert report.run_id == full_workspace.blueprint.run_id
