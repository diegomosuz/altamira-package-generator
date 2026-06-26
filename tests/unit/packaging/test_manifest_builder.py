"""Pruebas para ManifestBuilder."""

from xml.etree import ElementTree as ET

from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.metrics.models import (
    MetricStatus,
    PackageMetrics,
    ProgramMetrics,
    SystemMetrics,
)
from altamira_gen.packaging.manifest_builder import ManifestBuilder
from altamira_gen.packaging.result_models import LayerInventory, WorkspaceInventory
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import ValidationReport
from tests.unit.validation.conftest import _minimal_blueprint


def _make_metrics(bp) -> PackageMetrics:
    registry = ArtifactRegistry(bp)
    progs = list(registry.all_programs())
    prog_metrics = [
        ProgramMetrics(
            program_id=p.logical_id,
            physical_name=p.physical_name,
            physical_loc=100,
            logical_loc=80,
            business_loc=70,
            cyclomatic=3,
            coupling=2,
            target_loc_min=50,
            target_loc_max=200,
            target_cyclomatic_min=1,
            target_cyclomatic_max=10,
            target_coupling_min=0,
            target_coupling_max=10,
            loc_status=MetricStatus.IN_RANGE,
            cyclomatic_status=MetricStatus.IN_RANGE,
            coupling_status=MetricStatus.IN_RANGE,
        )
        for p in progs
    ]
    return PackageMetrics(
        blueprint_id=bp.id,
        run_id=bp.run_id,
        complexity_requested=ComplexityLevel.BAJA,
        systems=[
            SystemMetrics(
                system_id="SYS-001",
                programs=prog_metrics,
                median_loc=80.0,
                median_cyclomatic=3.0,
                median_coupling=2.0,
                complexity=ComplexityLevel.BAJA,
            )
        ],
        total_programs=len(prog_metrics),
        total_business_loc=70 * len(prog_metrics),
        median_loc=80.0,
        median_cyclomatic=3.0,
        total_coupling=2,
        package_score=3.0,
        package_classification=ComplexityLevel.BAJA,
        deviations=[],
        all_in_range=True,
        iteration=0,
    )


def _make_inventory() -> WorkspaceInventory:
    return WorkspaceInventory(
        layers=[
            LayerInventory(name="01-codigo", file_count=3, total_bytes=1000),
            LayerInventory(name="02-parametria", file_count=1, total_bytes=200),
        ],
        total_files=4,
        total_bytes=1200,
    )


def _make_report(bp) -> ValidationReport:
    return ValidationReport.from_issues(bp.run_id, "/ws", [])


def test_manifest_builds_xml_element(tmp_path):
    bp = _minimal_blueprint()
    root = ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=42,
    ).build()
    assert root.tag == "paquete"


def test_manifest_has_metadata(tmp_path):
    bp = _minimal_blueprint()
    root = ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=42,
    ).build()
    meta = root.find("metadata")
    assert meta is not None
    assert meta.findtext("run_id") == bp.run_id
    assert meta.findtext("seed") == "42"


def test_manifest_has_metricas(tmp_path):
    bp = _minimal_blueprint()
    root = ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=99,
    ).build()
    metricas = root.find("metricas")
    assert metricas is not None
    assert metricas.findtext("clasificacion") == "BAJA"


def test_manifest_write_produces_valid_xml(tmp_path):
    bp = _minimal_blueprint()
    path = tmp_path / "manifest.xml"
    ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=7,
    ).write(path)
    assert path.is_file()
    root = ET.parse(str(path)).getroot()
    assert root.tag == "paquete"


def test_manifest_includes_sha256_when_provided(tmp_path):
    bp = _minimal_blueprint()
    root = ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=1,
        zip_filename="PAQ_TEST.zip",
        zip_sha256="abc123",
    ).build()
    integ = root.find("integridad")
    assert integ is not None
    sha_el = integ.find("sha256")
    assert sha_el is not None
    assert sha_el.text == "abc123"


def test_manifest_validacion_puede_empaquetar(tmp_path):
    bp = _minimal_blueprint()
    root = ManifestBuilder(
        blueprint=bp,
        metrics=_make_metrics(bp),
        inventory=_make_inventory(),
        validation_report=_make_report(bp),
        seed=1,
    ).build()
    val = root.find("validacion")
    assert val is not None
    assert val.findtext("puede_empaquetar") == "true"
