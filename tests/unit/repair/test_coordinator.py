"""Pruebas para RepairCoordinator."""



from altamira_gen.repair.coordinator import RepairCoordinator
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)
from altamira_gen.validation.suite import ValidationSuite


class _NoIssuesValidator:
    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return []


class _SingleErrorValidator:
    """Retorna siempre el mismo error (para probar que se intenta reparar)."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return [
            ValidationIssue(
                code="STRUCT-001",
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STRUCTURE,
                message="directorio faltante",
            )
        ]


class _UnfixableErrorValidator:
    """Error que no puede resolverse determinísticamente."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        return [
            ValidationIssue(
                code="SQL-001",
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.SQL,
                message="tabla desconocida",
            )
        ]


def _make_coordinator(tmp_path, validator, max_cycles=3):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()
    suite = ValidationSuite(validators=[validator])
    return RepairCoordinator(
        blueprint=bp,
        registry=registry,
        workspace=ws,
        run_dir=tmp_path,
        suite=suite,
        max_cycles=max_cycles,
    )


def test_no_errors_resolved_immediately(tmp_path):
    coord = _make_coordinator(tmp_path, _NoIssuesValidator())
    result = coord.run()
    assert result.resolved
    assert result.cycles_run == 0
    assert not result.final_report.has_errors


def test_cycle_report_saved(tmp_path):
    coord = _make_coordinator(tmp_path, _NoIssuesValidator())
    coord.run()
    # Ciclo 0 siempre se guarda
    assert (tmp_path / "validation" / "cycle-0-report.json").is_file()


def test_final_report_saved(tmp_path):
    coord = _make_coordinator(tmp_path, _NoIssuesValidator())
    coord.run()
    assert (tmp_path / "validation-report.json").is_file()


def test_deterministic_repair_applied(tmp_path):
    coord = _make_coordinator(tmp_path, _SingleErrorValidator(), max_cycles=1)
    result = coord.run()
    # Después del ciclo 1, el directorio debe existir
    assert (tmp_path / "workspace" / "01-codigo" / "cobol").is_dir()
    assert result.cycles_run >= 1


def test_max_cycles_respected(tmp_path):
    coord = _make_coordinator(tmp_path, _UnfixableErrorValidator(), max_cycles=2)
    result = coord.run()
    assert result.cycles_run <= 2
    assert len(result.repair_results) <= 2


def test_unfixable_error_remains(tmp_path):
    coord = _make_coordinator(tmp_path, _UnfixableErrorValidator(), max_cycles=3)
    result = coord.run()
    assert result.final_report.has_errors
    assert not result.resolved


def test_repair_results_populated(tmp_path):
    coord = _make_coordinator(tmp_path, _UnfixableErrorValidator(), max_cycles=2)
    result = coord.run()
    assert len(result.repair_results) > 0
    for rr in result.repair_results:
        assert rr.cycle >= 1
