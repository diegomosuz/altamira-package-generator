"""Pruebas unitarias del SmokeTestRunner y utilidades de smoke tests.

Estas pruebas son rápidas y no requieren Docker.
Los tests @pytest.mark.slow usan pipeline completa (puede tardar > 60 s).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from altamira_gen.smoke.report import write_report
from altamira_gen.smoke.runner import SmokeProgramMetrics, SmokeTestResult, SmokeTestRunner

# ---------------------------------------------------------------------------
# Fixtures de rutas
# ---------------------------------------------------------------------------

_FIXTURES = Path(__file__).parents[3] / "tests" / "fixtures"
_BAJA_BP = _FIXTURES / "blueprints" / "prestamos_baja.json"
_MEDIA_BP = _FIXTURES / "blueprints" / "cuentas_media.json"
_ALTA_BP = _FIXTURES / "blueprints" / "tarjetas_alta_smoke.json"
_MUY_ALTA_BP = _FIXTURES / "blueprints" / "pagos_muy_alta_smoke.json"


# ---------------------------------------------------------------------------
# Tests de existencia de fixtures
# ---------------------------------------------------------------------------


def test_baja_blueprint_exists() -> None:
    assert _BAJA_BP.is_file(), f"Fixture no encontrado: {_BAJA_BP}"


def test_media_blueprint_exists() -> None:
    assert _MEDIA_BP.is_file(), f"Fixture no encontrado: {_MEDIA_BP}"


def test_alta_blueprint_exists() -> None:
    assert _ALTA_BP.is_file(), f"Fixture no encontrado: {_ALTA_BP}"


def test_muy_alta_blueprint_exists() -> None:
    assert _MUY_ALTA_BP.is_file(), f"Fixture no encontrado: {_MUY_ALTA_BP}"


def test_alta_blueprint_is_valid_json() -> None:
    data = json.loads(_ALTA_BP.read_text(encoding="utf-8"))
    assert data["complexity"] == "ALTA"
    assert data["module_code"] == "TAR"
    assert len(data["systems"]) >= 1
    assert len(data["systems"][0]["programs"]) >= 2


def test_muy_alta_blueprint_is_valid_json() -> None:
    data = json.loads(_MUY_ALTA_BP.read_text(encoding="utf-8"))
    assert data["complexity"] == "MUY_ALTA"
    assert data["module_code"] == "PAG"
    assert len(data["systems"]) >= 1
    assert len(data["systems"][0]["programs"]) >= 2


def test_alta_target_loc_in_alta_range() -> None:
    data = json.loads(_ALTA_BP.read_text(encoding="utf-8"))
    for loc in data["metric_targets"]["loc_by_program"]:
        assert 4000 <= loc <= 20000, f"LOC {loc} fuera de rango ALTA [4000,20000]"


def test_alta_target_cyclomatic_in_alta_range() -> None:
    data = json.loads(_ALTA_BP.read_text(encoding="utf-8"))
    for cyc in data["metric_targets"]["cyclomatic_by_program"]:
        assert 30 <= cyc <= 100, f"Ciclomática {cyc} fuera de rango ALTA [30,100]"


def test_muy_alta_target_loc_in_muy_alta_range() -> None:
    data = json.loads(_MUY_ALTA_BP.read_text(encoding="utf-8"))
    for loc in data["metric_targets"]["loc_by_program"]:
        assert 8000 <= loc <= 30000, f"LOC {loc} fuera de rango MUY_ALTA [8000,30000]"


def test_muy_alta_target_cyclomatic_in_muy_alta_range() -> None:
    data = json.loads(_MUY_ALTA_BP.read_text(encoding="utf-8"))
    for cyc in data["metric_targets"]["cyclomatic_by_program"]:
        assert 80 <= cyc <= 300, f"Ciclomática {cyc} fuera de rango MUY_ALTA [80,300]"


# ---------------------------------------------------------------------------
# Tests de SmokeTestResult y report
# ---------------------------------------------------------------------------


def test_smoke_test_result_as_dict() -> None:
    result = SmokeTestResult(
        profile="BAJA",
        unit="Préstamos",
        seed=42,
        status="PASS",
        reduced_scale=False,
        total_programs=3,
        per_program_metrics=[
            SmokeProgramMetrics(
                physical_name="ARPPRE001",
                loc=3500,
                cyclomatic=8.0,
                coupling=3,
                loc_in_range=True,
                cyclomatic_in_range=True,
            )
        ],
        zip_path="/output/packages/PAQ_test.zip",
        sha256="abc123",
        error_messages=[],
        duration_seconds=15.3,
    )
    d = result.as_dict()
    assert d["profile"] == "BAJA"
    assert d["status"] == "PASS"
    assert d["total_programs"] == 3
    assert len(d["per_program_metrics"]) == 1
    assert d["per_program_metrics"][0]["physical_name"] == "ARPPRE001"
    assert d["per_program_metrics"][0]["loc_in_range"] is True


def test_write_report(tmp_path: Path) -> None:
    results = [
        SmokeTestResult(
            profile="BAJA", unit="Préstamos", seed=42, status="PASS",
            reduced_scale=False, total_programs=3,
        ),
        SmokeTestResult(
            profile="ALTA", unit="Tarjetas", seed=42, status="PASS",
            reduced_scale=True, total_programs=4,
        ),
    ]
    report_path = write_report(results, tmp_path / "smoke-test-report")
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["overall_status"] == "PASS"
    assert report["profiles_tested"] == 2
    assert report["profiles_passed"] == 2
    assert len(report["results"]) == 2


def test_write_report_fail(tmp_path: Path) -> None:
    results = [
        SmokeTestResult(
            profile="BAJA", unit="Préstamos", seed=42, status="PASS",
            reduced_scale=False, total_programs=3,
        ),
        SmokeTestResult(
            profile="MUY_ALTA", unit="Pagos", seed=42, status="FAIL",
            reduced_scale=True, total_programs=3,
            error_messages=["ARPPAG001: LOC=1000 FUERA-RANGO"],
        ),
    ]
    report_path = write_report(results, tmp_path / "report")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["overall_status"] == "FAIL"
    assert report["profiles_failed"] == 1


def test_runner_unknown_profile(tmp_path: Path) -> None:
    runner = SmokeTestRunner(seed=42, output_dir=tmp_path, runs_dir=tmp_path)
    results = runner.run(["DESCONOCIDO"])
    assert len(results) == 1
    assert results[0].status == "ERROR"
    assert "Perfil desconocido" in results[0].error_messages[0]


# ---------------------------------------------------------------------------
# Tests lentos (pipeline completa ALTA y MUY_ALTA)
# ---------------------------------------------------------------------------


@pytest.mark.slow
def test_smoke_alta_pipeline_reduced(tmp_path: Path) -> None:
    """Smoke test ALTA: Fases 5-6 sin packaging. Verifica métricas por programa."""
    runner = SmokeTestRunner(seed=42, output_dir=tmp_path / "output", runs_dir=tmp_path / "runs")
    results = runner.run(["ALTA"])
    assert len(results) == 1
    r = results[0]
    assert r.status == "PASS", f"Smoke ALTA falló: {r.error_messages}"
    assert r.reduced_scale is True
    assert r.total_programs >= 1
    for pm in r.per_program_metrics:
        assert 4000 <= pm.loc <= 20000, f"{pm.physical_name}: LOC={pm.loc} fuera de ALTA"
        assert 30 <= pm.cyclomatic <= 100, f"{pm.physical_name}: cyc={pm.cyclomatic} fuera ALTA"


@pytest.mark.slow
def test_smoke_muy_alta_pipeline_reduced(tmp_path: Path) -> None:
    """Smoke test MUY_ALTA: Fases 5-6 sin packaging. Verifica métricas por programa."""
    runner = SmokeTestRunner(seed=42, output_dir=tmp_path / "output", runs_dir=tmp_path / "runs")
    results = runner.run(["MUY_ALTA"])
    assert len(results) == 1
    r = results[0]
    assert r.status == "PASS", f"Smoke MUY_ALTA falló: {r.error_messages}"
    assert r.reduced_scale is True
    assert r.total_programs >= 1
    for pm in r.per_program_metrics:
        assert 8000 <= pm.loc <= 30000, f"{pm.physical_name}: LOC={pm.loc} fuera MUY_ALTA"
        assert 80 <= pm.cyclomatic <= 300, f"{pm.physical_name}: cyc={pm.cyclomatic} fuera"
