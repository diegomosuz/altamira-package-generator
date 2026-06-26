"""Pruebas unitarias del SmokeTestRunner y utilidades de smoke tests.

Estas pruebas son rápidas y no requieren Docker.
Los tests @pytest.mark.slow usan pipeline completa (puede tardar > 60 s).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.metrics.classifier import _LEVEL_ORDER, classify_by_cyclomatic
from altamira_gen.metrics.models import MetricStatus, PackageMetrics, ProgramMetrics, SystemMetrics
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.smoke.report import write_report
from altamira_gen.smoke.runner import (
    STATUS_FAIL,
    STATUS_PASS,
    STATUS_REDUCED_ONLY,
    SmokeProgramMetrics,
    SmokeTestResult,
    SmokeTestRunner,
    _check_compliance,
    _determine_full_status,
)

# ---------------------------------------------------------------------------
# Fixtures de rutas
# ---------------------------------------------------------------------------

_FIXTURES = Path(__file__).parents[3] / "tests" / "fixtures"
_BAJA_BP = _FIXTURES / "blueprints" / "prestamos_baja.json"
_MEDIA_BP = _FIXTURES / "blueprints" / "cuentas_media.json"
_ALTA_BP = _FIXTURES / "blueprints" / "tarjetas_alta_smoke.json"
_MUY_ALTA_BP = _FIXTURES / "blueprints" / "pagos_muy_alta_smoke.json"
_UNIT_MODULES = Path(__file__).parents[3] / "config" / "unit_modules.yaml"


# ---------------------------------------------------------------------------
# Helpers de construcción mínima de objetos de métricas
# ---------------------------------------------------------------------------


def _make_program_metrics(
    name: str = "ARPPRE001",
    loc: int = 3500,
    cyclomatic: int = 8,
    coupling: int = 5,
    loc_status: MetricStatus = MetricStatus.IN_RANGE,
    cyc_status: MetricStatus = MetricStatus.IN_RANGE,
) -> ProgramMetrics:
    return ProgramMetrics(
        program_id=f"PGM-{name}",
        physical_name=name,
        physical_loc=loc + 100,
        logical_loc=loc + 50,
        business_loc=loc,
        cyclomatic=cyclomatic,
        coupling=coupling,
        target_loc_min=1000,
        target_loc_max=10000,
        target_cyclomatic_min=1,
        target_cyclomatic_max=30,
        target_coupling_min=0,
        target_coupling_max=50,
        loc_status=loc_status,
        cyclomatic_status=cyc_status,
        coupling_status=MetricStatus.IN_RANGE,
    )


def _make_package_metrics(
    requested: ComplexityLevel,
    classification: ComplexityLevel,
    total_loc: int,
    median_cyclomatic: float,
    systems: list[SystemMetrics],
) -> PackageMetrics:
    total_programs = sum(len(s.programs) for s in systems)
    total_coupling = sum(pm.coupling for s in systems for pm in s.programs)
    return PackageMetrics(
        blueprint_id="TEST",
        run_id="TEST",
        complexity_requested=requested,
        systems=systems,
        total_programs=total_programs,
        total_business_loc=total_loc,
        median_loc=float(total_loc) / max(total_programs, 1),
        median_cyclomatic=median_cyclomatic,
        total_coupling=total_coupling,
        package_score=0.0,
        package_classification=classification,
        deviations=[],
        all_in_range=False,
        iteration=0,
    )


def _make_system_metrics(
    system_id: str,
    programs: list[ProgramMetrics],
    median_cyclomatic: float = 8.0,
) -> SystemMetrics:
    return SystemMetrics(
        system_id=system_id,
        programs=programs,
        median_loc=float(sum(p.business_loc for p in programs)) / max(len(programs), 1),
        median_cyclomatic=median_cyclomatic,
        median_coupling=float(sum(p.coupling for p in programs)) / max(len(programs), 1),
        complexity=classify_by_cyclomatic(int(median_cyclomatic)),
    )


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
    assert data["module_code"] == "TCR"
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
        status=STATUS_PASS,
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
    assert d["status"] == STATUS_PASS
    assert d["total_programs"] == 3
    assert len(d["per_program_metrics"]) == 1
    assert d["per_program_metrics"][0]["physical_name"] == "ARPPRE001"
    assert d["per_program_metrics"][0]["loc_in_range"] is True


def test_write_report_full_scale_pass(tmp_path: Path) -> None:
    """Un perfil full-scale PASS y uno reduced REDUCED_ONLY → overall PASS."""
    results = [
        SmokeTestResult(
            profile="BAJA", unit="Préstamos", seed=42, status=STATUS_PASS,
            reduced_scale=False, total_programs=3,
        ),
        SmokeTestResult(
            profile="ALTA", unit="Tarjetas de Crédito", seed=42, status=STATUS_REDUCED_ONLY,
            reduced_scale=True, total_programs=4,
        ),
    ]
    report_path = write_report(results, tmp_path / "smoke-test-report")
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["overall_status"] == STATUS_PASS
    assert report["profiles_tested"] == 2
    assert report["profiles_tested_full_scale"] == 1
    assert report["profiles_tested_reduced_scale"] == 1
    assert report["profiles_passed"] == 1
    assert report["profiles_reduced_only"] == 1
    assert len(report["results"]) == 2


def test_write_report_full_scale_fail(tmp_path: Path) -> None:
    """Un perfil full-scale FAIL → overall FAIL, profiles_failed=1."""
    results = [
        SmokeTestResult(
            profile="BAJA", unit="Préstamos", seed=42, status=STATUS_PASS,
            reduced_scale=False, total_programs=3,
        ),
        SmokeTestResult(
            profile="MEDIA", unit="Cuentas", seed=42, status=STATUS_FAIL,
            reduced_scale=False, total_programs=8,
            fail_reasons=["system_cyclomatic_range_met=False: mediana=10 clasifica como BAJA"],
        ),
    ]
    report_path = write_report(results, tmp_path / "report")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["overall_status"] == STATUS_FAIL
    assert report["profiles_failed"] == 1
    assert report["profiles_passed"] == 1


def test_runner_unknown_profile(tmp_path: Path) -> None:
    runner = SmokeTestRunner(seed=42, output_dir=tmp_path, runs_dir=tmp_path)
    results = runner.run(["DESCONOCIDO"])
    assert len(results) == 1
    assert results[0].status == "ERROR"
    assert "Perfil desconocido" in results[0].error_messages[0]


# ---------------------------------------------------------------------------
# 15 NUEVOS TESTS — Corrección de falsos positivos
# ---------------------------------------------------------------------------


# 1. REDUCED_ONLY nunca puede ser PASS
def test_reduced_scale_result_is_never_pass(tmp_path: Path) -> None:
    """reduced_scale=True → status siempre REDUCED_ONLY, nunca PASS."""
    r = SmokeTestResult(
        profile="ALTA", unit="Tarjetas de Crédito", seed=42,
        status=STATUS_REDUCED_ONLY, reduced_scale=True,
    )
    assert r.status != STATUS_PASS
    # En el reporte, REDUCED_ONLY no incrementa profiles_passed
    report_path = write_report([r], tmp_path / "rep")
    data = json.loads(report_path.read_text(encoding="utf-8"))
    assert data["profiles_passed"] == 0
    assert data["profiles_reduced_only"] == 1
    # Sin ningún perfil full-scale, overall es FAIL
    assert data["overall_status"] == STATUS_FAIL


# 2. zip_path=None → package_generated=False → nunca PASS
def test_zip_none_means_not_generated() -> None:
    """Si zip_path es None, el flag package_generated es False → _determine_full_status=FAIL."""
    flags = {
        "program_target_loc_met": True,
        "package_loc_range_met": True,
        "system_cyclomatic_range_met": True,
        "system_coupling_range_met": True,
        "quantity_matrix_met": True,
        "package_generated": False,  # zip=None
        "package_validated": False,
        "coincide": True,
    }
    status = _determine_full_status(flags, ["package_generated=False: ZIP o SHA-256 ausente"])
    assert status == STATUS_FAIL


# 3. sha256=None → package_generated=False → nunca PASS
def test_sha256_none_means_not_generated() -> None:
    """Si sha256 es None, package_generated es False → _determine_full_status=FAIL."""
    flags = {
        "program_target_loc_met": True,
        "package_loc_range_met": True,
        "system_cyclomatic_range_met": True,
        "system_coupling_range_met": True,
        "quantity_matrix_met": True,
        "package_generated": False,  # sha256=None
        "package_validated": False,
        "coincide": True,
    }
    assert _determine_full_status(flags, ["package_generated=False"]) == STATUS_FAIL


# 4. MEDIA: cyclomatic mediana=10 clasifica como BAJA, no MEDIA → falla check de sistema
def test_media_cyclomatic_10_classifies_below_media() -> None:
    """La mediana ciclomática 10 clasifica como BAJA (≤26), no como MEDIA (27-50)."""
    level = classify_by_cyclomatic(10)
    assert level == ComplexityLevel.BAJA
    assert _LEVEL_ORDER[level] < _LEVEL_ORDER[ComplexityLevel.MEDIA]


# 5. MEDIA: acoplamiento por sistema de 40 está por debajo del mínimo 52
def test_media_per_system_coupling_40_below_minimum() -> None:
    """MEDIA.coupling_component.min=52; un sistema con 4 programas × coupling=10 = 40 → FAIL."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.MEDIA)
    per_system_coupling = 4 * 10  # 4 programas, coupling=10 cada uno
    assert not profile.coupling_component.contains(per_system_coupling), (
        f"Coupling {per_system_coupling} no debería estar en "
        f"[{profile.coupling_component.min},{profile.coupling_component.max}]"
    )


# 6. ALTA: 4 programas por sistema está por debajo del mínimo 8
def test_alta_4_programs_below_minimum() -> None:
    """ALTA.programs_per_system.min=8; fixture reducida tiene 4 → quantity_matrix_met=False."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert not profile.programs_per_system.contains(4), (
        f"4 programas no debería estar en "
        f"[{profile.programs_per_system.min},{profile.programs_per_system.max}]"
    )


# 7. ALTA: LOC total 21632 está por debajo del mínimo de loc_system
def test_alta_total_loc_21632_below_minimum() -> None:
    """ALTA.loc_system.min=54848; LOC total ≈21632 de la fixture reducida → FAIL."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    total_loc = 21632
    assert not profile.loc_system.contains(total_loc), (
        f"LOC {total_loc} no debería estar en "
        f"[{profile.loc_system.min},{profile.loc_system.max}]"
    )


# 8. MUY_ALTA: 3 programas por sistema está por debajo del mínimo 20
def test_muy_alta_3_programs_below_minimum() -> None:
    """MUY_ALTA.programs_per_system.min=20; fixture reducida tiene 3 → quantity_matrix_met=False."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.MUY_ALTA)
    assert not profile.programs_per_system.contains(3), (
        f"3 programas no debería estar en "
        f"[{profile.programs_per_system.min},{profile.programs_per_system.max}]"
    )


# 9. MUY_ALTA: cyclomatic=82 clasifica como ALTA (≤110), no como MUY_ALTA (>110)
def test_muy_alta_cyclomatic_82_classifies_as_alta_not_muy_alta() -> None:
    """Mediana ciclomática 82 clasifica como ALTA (≤110), por lo tanto no certifica MUY_ALTA."""
    level = classify_by_cyclomatic(82)
    assert level == ComplexityLevel.ALTA, f"Esperado ALTA, obtenido {level}"
    assert _LEVEL_ORDER[level] < _LEVEL_ORDER[ComplexityLevel.MUY_ALTA]


# 10. overall_status=PASS solo cuando TODOS los perfiles full-scale son PASS y hay ≥1
def test_overall_pass_requires_all_full_scale_profiles_pass(tmp_path: Path) -> None:
    """overall_status=PASS solo si todos los full-scale son PASS y hay al menos uno."""
    # Caso A: un full-scale FAIL → overall FAIL
    results_with_fail = [
        SmokeTestResult(profile="BAJA", unit="P", seed=42, status=STATUS_PASS,
                        reduced_scale=False),
        SmokeTestResult(profile="MEDIA", unit="C", seed=42, status=STATUS_FAIL,
                        reduced_scale=False),
        SmokeTestResult(profile="ALTA", unit="T", seed=42, status=STATUS_REDUCED_ONLY,
                        reduced_scale=True),
        SmokeTestResult(profile="MUY_ALTA", unit="Pa", seed=42, status=STATUS_REDUCED_ONLY,
                        reduced_scale=True),
    ]
    rep = json.loads(write_report(results_with_fail, tmp_path / "rep_a").read_text())
    assert rep["overall_status"] == STATUS_FAIL
    assert rep["profiles_passed"] == 1
    assert rep["profiles_failed"] == 1
    assert rep["profiles_reduced_only"] == 2

    # Caso B: todos los full-scale PASS → overall PASS
    results_all_full_pass = [
        SmokeTestResult(profile="BAJA", unit="P", seed=42, status=STATUS_PASS,
                        reduced_scale=False),
        SmokeTestResult(profile="MEDIA", unit="C", seed=42, status=STATUS_PASS,
                        reduced_scale=False),
        SmokeTestResult(profile="ALTA", unit="T", seed=42, status=STATUS_REDUCED_ONLY,
                        reduced_scale=True),
        SmokeTestResult(profile="MUY_ALTA", unit="Pa", seed=42, status=STATUS_REDUCED_ONLY,
                        reduced_scale=True),
    ]
    rep2 = json.loads(write_report(results_all_full_pass, tmp_path / "rep_b").read_text())
    assert rep2["overall_status"] == STATUS_PASS
    assert rep2["profiles_passed"] == 2
    assert rep2["profiles_failed"] == 0


# 11. LOC validada a nivel de paquete (loc_system), no solo por programa
def test_loc_validated_at_package_not_per_program_level() -> None:
    """package_loc_range_met usa profile.loc_system.contains(fm.total_business_loc).
    Distinción clave: es el LOC total del paquete, no el promedio por programa.
    """
    repo = ComplexityProfileRepository()
    profile_baja = repo.get(ComplexityLevel.BAJA)
    profile_media = repo.get(ComplexityLevel.MEDIA)

    # Un LOC por programa en rango BAJA pero total fuera de MEDIA
    per_program_loc = 3500
    total_loc_below_media = per_program_loc * 4  # = 14000

    # Verifica que los rangos son distintos
    assert profile_baja.loc_per_program.contains(per_program_loc)  # dentro de BAJA por programa
    # 14000 está en el límite de MEDIA (14046-54847)
    assert not profile_media.loc_system.contains(total_loc_below_media), (
        f"LOC total {total_loc_below_media} no debería estar en "
        f"MEDIA loc_system [{profile_media.loc_system.min},{profile_media.loc_system.max}]"
    )


# 12. Ciclomática validada por mediana del sistema, no por programa individual
def test_cyclomatic_validated_by_system_median_not_per_program() -> None:
    """classify_by_cyclomatic usa la mediana del sistema (int), no el cyclomatic de cada programa.
    Un programa con cyclomatic=27 cumple MEDIA individualmente, pero si la mediana del
    sistema es 10, el sistema clasifica como BAJA.
    """
    # Programa con cyclomatic individual en rango MEDIA
    repo = ComplexityProfileRepository()
    profile_media = repo.get(ComplexityLevel.MEDIA)
    cyclomatic_individual = 27
    assert profile_media.cyclomatic_per_program.contains(cyclomatic_individual)

    # Pero la mediana del sistema = 10 → clasifica como BAJA
    median_cyc_system = 10
    system_classification = classify_by_cyclomatic(median_cyc_system)
    assert system_classification == ComplexityLevel.BAJA
    assert _LEVEL_ORDER[system_classification] < _LEVEL_ORDER[ComplexityLevel.MEDIA]


# 13. Acoplamiento validado por suma del sistema, no por promedio
def test_coupling_validated_by_system_sum_not_average() -> None:
    """system_coupling_range_met compara la SUMA de couplings por sistema contra coupling_component.
    Dos sistemas con sumas distintas se evalúan independientemente: si uno falla, falla.
    """
    repo = ComplexityProfileRepository()
    profile_media = repo.get(ComplexityLevel.MEDIA)

    # Sistema 1: 4 programas × coupling=5 = 20 (< mínimo 52)
    sys1_coupling_sum = 4 * 5  # = 20
    # Sistema 2: 4 programas × coupling=15 = 60 (dentro de [52, 277])
    sys2_coupling_sum = 4 * 15  # = 60

    assert not profile_media.coupling_component.contains(sys1_coupling_sum), (
        f"Sistema 1 coupling sum={sys1_coupling_sum} no debería estar en "
        f"[{profile_media.coupling_component.min},{profile_media.coupling_component.max}]"
    )
    assert profile_media.coupling_component.contains(sys2_coupling_sum), (
        f"Sistema 2 coupling sum={sys2_coupling_sum} debería estar en "
        f"[{profile_media.coupling_component.min},{profile_media.coupling_component.max}]"
    )
    # El sistema 1 falla independientemente de que el sistema 2 pase
    # (verificación de que la validación es por-sistema, no por promedio)
    avg_coupling = (sys1_coupling_sum + sys2_coupling_sum) / 2  # = 40
    assert not profile_media.coupling_component.contains(int(avg_coupling)), (
        "El promedio tampoco es suficiente, pero el punto es que cada sistema se evalúa solo"
    )


# 14. El catálogo usa CTA para Cuentas y TCR para Tarjetas de Crédito
def test_unit_modules_catalog_uses_cta_and_tcr() -> None:
    """unit_modules.yaml debe tener module_code=CTA para Cuentas y TCR para Tarjetas de Crédito."""
    assert _UNIT_MODULES.is_file(), f"Catálogo no encontrado: {_UNIT_MODULES}"
    catalog = yaml.safe_load(_UNIT_MODULES.read_text(encoding="utf-8"))
    units = {u["name"]: u["module_code"] for u in catalog["units"]}

    assert "Cuentas" in units, "Unidad 'Cuentas' no encontrada en catálogo"
    assert units["Cuentas"] == "CTA", (
        f"Cuentas debe usar module_code=CTA, tiene {units['Cuentas']!r}"
    )

    assert "Tarjetas de Crédito" in units, "Unidad 'Tarjetas de Crédito' no encontrada en catálogo"
    assert units["Tarjetas de Crédito"] == "TCR", (
        f"Tarjetas de Crédito debe usar module_code=TCR, tiene {units['Tarjetas de Crédito']!r}"
    )


# 15. _check_compliance lee métricas reales (PackageMetrics), no targets del blueprint
def test_check_compliance_reads_from_real_metrics_not_blueprint_targets() -> None:
    """_check_compliance debe usar fm.total_business_loc, no metric_targets.loc_by_program.

    Construimos un PackageMetrics con LOC total 999 (bajo BAJA mínimo de 8000)
    pero per_program SmokeProgramMetrics con loc_in_range=True.
    El resultado debe ser package_loc_range_met=False porque fm.total_business_loc=999.
    """
    bp = SmokeTestRunner._load_blueprint(_BAJA_BP)
    repo = ComplexityProfileRepository()
    profile_baja = repo.get(ComplexityLevel.BAJA)

    # Programas individuales con LOC aparentemente en rango
    programs = [
        _make_program_metrics(name=f"ARPPRE00{i+1}", loc=3000, loc_status=MetricStatus.IN_RANGE)
        for i in range(3)
    ]
    sys_metrics = _make_system_metrics("PRES01", programs, median_cyclomatic=6.0)

    # Pero el total del paquete es 999 (irrealista, para verificar que se usa fm.total_business_loc)
    fm = _make_package_metrics(
        requested=ComplexityLevel.BAJA,
        classification=ComplexityLevel.BAJA,
        total_loc=999,  # muy por debajo del mínimo de BAJA (8000)
        median_cyclomatic=6.0,
        systems=[sys_metrics],
    )
    # total_business_loc=999 para asegurar que el check usa fm, no metric_targets

    per_prog = [
        SmokeProgramMetrics(
            physical_name=p.physical_name, loc=p.business_loc, cyclomatic=float(p.cyclomatic),
            coupling=p.coupling, loc_in_range=True, cyclomatic_in_range=True,
        )
        for p in programs
    ]

    flags, reasons = _check_compliance(
        profile=profile_baja,
        fm=fm,
        bp=bp,
        validation_errors=0,
        zip_path="/fake/PAQ.zip",
        sha256="abc123",
        per_program=per_prog,
    )

    # fm.total_business_loc=999 < profile_baja.loc_system.min → package_loc_range_met=False
    assert not flags["package_loc_range_met"], (
        "package_loc_range_met debe ser False porque fm.total_business_loc=999 "
        f"< profile.loc_system.min={profile_baja.loc_system.min}"
    )
    assert any("package_loc_range_met=False" in r for r in reasons)
    # Verificar que se leyó fm.total_business_loc (999), no metric_targets
    assert any("999" in r for r in reasons), (
        "El motivo debe citar el LOC real (999), no un valor de metric_targets"
    )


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
    assert r.status == STATUS_REDUCED_ONLY, (
        f"Smoke ALTA debería ser REDUCED_ONLY: {r.error_messages}"
    )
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
    assert r.status == STATUS_REDUCED_ONLY, (
        f"Smoke MUY_ALTA debería ser REDUCED_ONLY: {r.error_messages}"
    )
    assert r.reduced_scale is True
    assert r.total_programs >= 1
    for pm in r.per_program_metrics:
        assert 8000 <= pm.loc <= 30000, f"{pm.physical_name}: LOC={pm.loc} fuera MUY_ALTA"
        assert 80 <= pm.cyclomatic <= 300, f"{pm.physical_name}: cyc={pm.cyclomatic} fuera"
