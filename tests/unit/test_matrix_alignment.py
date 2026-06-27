"""12 tests de alineación con la matriz oficial Altamira.

Verifica que:
- Los fixtures ALTA y MUY_ALTA caen dentro de los rangos del YAML corregido.
- validate_zip_profile() rechaza manifests con total_programas/copybooks/tablas fuera de rango.
- ManifestBuilder escribe total_copybooks y total_tablas en <metricas>.
- El YAML es la única fuente de verdad consumida por validate_zip_profile.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.packaging.zip_inspector import validate_zip_profile
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FIXTURES = Path(__file__).parents[1] / "fixtures" / "blueprints"


def _load_fixture(name: str) -> dict:
    return json.loads((_FIXTURES / name).read_text(encoding="utf-8"))


def _make_manifest_zip(
    path: Path,
    *,
    complexity: str = "BAJA",
    total_loc: int = 10000,
    total_programas: int = 3,
    total_copybooks: int = 4,
    total_tablas: int = 2,
    clasificacion: str = "BAJA",
    ciclomatica_mediana: str = "8.00",
) -> Path:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<paquete>"
        "<metadata>"
        f"<run_id>test</run_id>"
        f"<complejidad>{complexity}</complejidad>"
        "</metadata>"
        "<metricas>"
        f"<total_loc>{total_loc}</total_loc>"
        f"<ciclomatica_mediana>{ciclomatica_mediana}</ciclomatica_mediana>"
        "<acoplamiento_total>20</acoplamiento_total>"
        f"<total_programas>{total_programas}</total_programas>"
        f"<total_copybooks>{total_copybooks}</total_copybooks>"
        f"<total_tablas>{total_tablas}</total_tablas>"
        f"<clasificacion>{clasificacion}</clasificacion>"
        "</metricas>"
        "</paquete>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("manifest.xml", xml)
    return path


# ---------------------------------------------------------------------------
# T01–T05: ALTA fixture quantities dentro del perfil oficial
# ---------------------------------------------------------------------------


def test_alta_fixture_total_programs_in_range() -> None:
    """T01: tarjetas_alta_full.json — total_programs en [20,40]."""
    bp = _load_fixture("tarjetas_alta_full.json")
    total = sum(len(s["programs"]) for s in bp["systems"])
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert profile.programs_total.contains(total), (
        f"total_programs={total} no está en "
        f"[{profile.programs_total.min},{profile.programs_total.max}]"
    )


def test_alta_fixture_total_copybooks_in_range() -> None:
    """T02: tarjetas_alta_full.json — total_copybooks en [25,50]."""
    bp = _load_fixture("tarjetas_alta_full.json")
    total = sum(len(s["copybooks"]) for s in bp["systems"])
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert profile.copybooks_total.contains(total), (
        f"total_copybooks={total} no está en "
        f"[{profile.copybooks_total.min},{profile.copybooks_total.max}]"
    )


def test_alta_fixture_total_tablas_in_range() -> None:
    """T03: tarjetas_alta_full.json — total_tablas en [10,20]."""
    bp = _load_fixture("tarjetas_alta_full.json")
    total = sum(len(s["tables"]) for s in bp["systems"])
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert profile.tables.contains(total), (
        f"total_tablas={total} no está en [{profile.tables.min},{profile.tables.max}]"
    )


def test_alta_fixture_num_jobs_in_range() -> None:
    """T04: tarjetas_alta_full.json — num_jobs en [8,15]."""
    bp = _load_fixture("tarjetas_alta_full.json")
    num_jobs = len(bp.get("jobs", []))
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert profile.jobs.contains(num_jobs), (
        f"num_jobs={num_jobs} no está en [{profile.jobs.min},{profile.jobs.max}]"
    )


def test_alta_fixture_num_rules_in_range() -> None:
    """T05: tarjetas_alta_full.json — num_rules en [21,30]."""
    bp = _load_fixture("tarjetas_alta_full.json")
    num_rules = len(bp.get("rules", []))
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.ALTA)
    assert profile.rules.contains(num_rules), (
        f"num_rules={num_rules} no está en [{profile.rules.min},{profile.rules.max}]"
    )


# ---------------------------------------------------------------------------
# T06–T07: MUY_ALTA fixture — target_loc reducido a 4000
# ---------------------------------------------------------------------------


def test_muy_alta_fixture_target_loc_per_program_in_range() -> None:
    """T06: pagos_muy_alta_full.json — target_loc=4000 está en loc_per_program [3500,5500]."""
    bp = _load_fixture("pagos_muy_alta_full.json")
    locs = [p["target_loc"] for s in bp["systems"] for p in s["programs"]]
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.MUY_ALTA)
    for loc in locs:
        assert profile.loc_per_program.contains(loc), (
            f"target_loc={loc} no está en "
            f"[{profile.loc_per_program.min},{profile.loc_per_program.max}]"
        )


def test_muy_alta_fixture_total_loc_in_system_range() -> None:
    """T07: pagos_muy_alta_full.json — 80 programas × 4000 LOC = 320K en [250K,500K]."""
    bp = _load_fixture("pagos_muy_alta_full.json")
    total_programs = sum(len(s["programs"]) for s in bp["systems"])
    # target_loc=4000 para todos los programas
    target_loc_per_prog = bp["systems"][0]["programs"][0]["target_loc"]
    estimated_total = total_programs * target_loc_per_prog
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.MUY_ALTA)
    assert profile.loc_system.contains(estimated_total), (
        f"total_loc estimado={estimated_total} "
        f"({total_programs} × {target_loc_per_prog}) "
        f"no está en [{profile.loc_system.min},{profile.loc_system.max}]"
    )


# ---------------------------------------------------------------------------
# T08–T10: validate_zip_profile valida total_programas, copybooks, tablas
# ---------------------------------------------------------------------------


def test_validate_zip_profile_rejects_programs_out_of_range(tmp_path: Path) -> None:
    """T08: total_programas=1 para BAJA (min=3) → profile_valid=False."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    # 1 < min=3 → fuera de rango
    assert not profile.programs_total.contains(1)

    z = _make_manifest_zip(
        tmp_path / "t08.zip",
        complexity="BAJA",
        total_loc=10000,
        total_programas=1,  # fuera de [3,6]
        total_copybooks=4,
        total_tablas=2,
        clasificacion="BAJA",
    )
    valid, reasons = validate_zip_profile(z)
    assert not valid, f"Debería fallar con total_programas=1 < min=3; reasons={reasons}"
    assert any("total_programas" in r for r in reasons), (
        f"La razón debe citar total_programas: {reasons}"
    )


def test_validate_zip_profile_rejects_copybooks_out_of_range(tmp_path: Path) -> None:
    """T09: total_copybooks=2 para BAJA (min=4) → profile_valid=False."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    assert not profile.copybooks_total.contains(2)

    z = _make_manifest_zip(
        tmp_path / "t09.zip",
        complexity="BAJA",
        total_loc=10000,
        total_programas=3,
        total_copybooks=2,  # fuera de [4,8]
        total_tablas=2,
        clasificacion="BAJA",
    )
    valid, reasons = validate_zip_profile(z)
    assert not valid, f"Debería fallar con total_copybooks=2 < min=4; reasons={reasons}"
    assert any("total_copybooks" in r for r in reasons), (
        f"La razón debe citar total_copybooks: {reasons}"
    )


def test_validate_zip_profile_rejects_tablas_out_of_range(tmp_path: Path) -> None:
    """T10: total_tablas=10 para BAJA (max=4) → profile_valid=False."""
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    assert not profile.tables.contains(10)

    z = _make_manifest_zip(
        tmp_path / "t10.zip",
        complexity="BAJA",
        total_loc=10000,
        total_programas=3,
        total_copybooks=4,
        total_tablas=10,  # fuera de [2,4]
        clasificacion="BAJA",
    )
    valid, reasons = validate_zip_profile(z)
    assert not valid, f"Debería fallar con total_tablas=10 > max=4; reasons={reasons}"
    assert any("total_tablas" in r for r in reasons), (
        f"La razón debe citar total_tablas: {reasons}"
    )


# ---------------------------------------------------------------------------
# T11–T12: ManifestBuilder escribe total_copybooks y total_tablas en <metricas>
# ---------------------------------------------------------------------------


def test_manifest_builder_writes_total_copybooks() -> None:
    """T11: ManifestBuilder incluye <total_copybooks> en <metricas>."""
    import tests.unit.packaging.test_manifest_builder as mb_tests
    from altamira_gen.packaging.manifest_builder import ManifestBuilder
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    total_cpb = sum(len(s.copybooks) for s in bp.systems)

    root = ManifestBuilder(
        blueprint=bp,
        metrics=mb_tests._make_metrics(bp),
        inventory=mb_tests._make_inventory(),
        validation_report=mb_tests._make_report(bp),
        seed=1,
    ).build()

    met = root.find("metricas")
    assert met is not None, "No hay sección <metricas>"
    el = met.find("total_copybooks")
    assert el is not None, "<total_copybooks> no está en <metricas>"
    assert int(el.text or "0") == total_cpb, (
        f"total_copybooks={el.text!r} != esperado={total_cpb}"
    )


def test_manifest_builder_writes_total_tablas() -> None:
    """T12: ManifestBuilder incluye <total_tablas> en <metricas>."""
    import tests.unit.packaging.test_manifest_builder as mb_tests
    from altamira_gen.packaging.manifest_builder import ManifestBuilder
    from tests.unit.validation.conftest import _minimal_blueprint

    bp = _minimal_blueprint()
    total_tab = sum(len(s.tables) for s in bp.systems)

    root = ManifestBuilder(
        blueprint=bp,
        metrics=mb_tests._make_metrics(bp),
        inventory=mb_tests._make_inventory(),
        validation_report=mb_tests._make_report(bp),
        seed=1,
    ).build()

    met = root.find("metricas")
    assert met is not None, "No hay sección <metricas>"
    el = met.find("total_tablas")
    assert el is not None, "<total_tablas> no está en <metricas>"
    assert int(el.text or "0") == total_tab, (
        f"total_tablas={el.text!r} != esperado={total_tab}"
    )
