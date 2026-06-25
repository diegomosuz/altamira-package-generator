"""Pruebas para MetricsValidator."""

import json
from datetime import UTC, datetime

from altamira_gen.validation.metrics_validator import MetricsValidator
from altamira_gen.validation.models import ValidationSeverity


def test_metrics_missing_is_warning(full_workspace):
    # No hay metrics.json → warning METR-001
    issues = MetricsValidator().validate(full_workspace)
    metr001 = [
        i
        for i in issues
        if i.code == "METR-001" and i.severity == ValidationSeverity.WARNING
    ]
    assert len(metr001) == 1


def test_metrics_present_no_critical_error(full_workspace, tmp_path):
    from altamira_gen.domain.models import ComplexityLevel

    metrics_data = {
        "blueprint_id": "bp-test",
        "run_id": "run-test",
        "complexity_requested": ComplexityLevel.BAJA,
        "systems": [],
        "total_programs": 1,
        "total_business_loc": 10,
        "median_loc": 10.0,
        "median_cyclomatic": 2.0,
        "total_coupling": 1,
        "package_score": 1.0,
        "package_classification": ComplexityLevel.BAJA,
        "deviations": [],
        "all_in_range": False,
        "iteration": 0,
        "computed_at": datetime.now(UTC).isoformat(),
    }
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text(json.dumps(metrics_data), encoding="utf-8")
    full_workspace.metrics_path = metrics_path

    issues = MetricsValidator().validate(full_workspace)
    metr001_errors = [
        i
        for i in issues
        if i.code == "METR-001" and i.severity == ValidationSeverity.ERROR
    ]
    assert metr001_errors == []


def test_metrics_invalid_json_is_error(full_workspace, tmp_path):
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text("not json {{{", encoding="utf-8")
    full_workspace.metrics_path = metrics_path
    issues = MetricsValidator().validate(full_workspace)
    assert any(i.code == "METR-001" for i in issues)
