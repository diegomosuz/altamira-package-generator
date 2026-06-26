"""Pruebas para PackageBuilder."""

import json
import zipfile
from datetime import UTC, datetime

import pytest

from altamira_gen.packaging.package_builder import PackageBuilder, PackageBuildError
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
)
from tests.unit.packaging.test_manifest_builder import _make_metrics
from tests.unit.validation.conftest import _minimal_blueprint

_FIXED_TS = datetime(2025, 1, 15, 10, 30, 0, tzinfo=UTC)


def _make_workspace(tmp_path, bp):
    ws = tmp_path / "workspace"
    for layer in [
        "01-codigo/cobol", "01-codigo/copybooks", "02-parametria/ddl", "04-batch/controlm"
    ]:
        (ws / layer).mkdir(parents=True)
    (ws / "01-codigo" / "cobol" / "TSTP001.cbl").write_text(
        "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TSTP001.\n"
        "       DATA DIVISION.\n       PROCEDURE DIVISION.\n       STOP RUN.\n",
        encoding="utf-8",
    )
    (ws / "01-codigo" / "copybooks" / "TSTC001.cpy").write_text(
        "       01 WS-X PIC X.\n", encoding="utf-8"
    )
    (ws / "02-parametria" / "ddl" / "TSTTAB1.sql").write_text(
        "CREATE TABLE DBOALT.TSTTAB1 (ID INTEGER NOT NULL);\n", encoding="utf-8"
    )
    return ws


def _make_clean_report(bp):
    return ValidationReport.from_issues(bp.run_id, "/ws", [])


def _make_error_report(bp):
    issues = [
        ValidationIssue(
            code="STRUCT-001",
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.STRUCTURE,
            message="directorio faltante",
        )
    ]
    return ValidationReport.from_issues(bp.run_id, "/ws", issues)


def _builder(tmp_path, bp, report, output_dir):
    ws = _make_workspace(tmp_path, bp)
    registry = ArtifactRegistry(bp)
    return PackageBuilder(
        blueprint=bp,
        registry=registry,
        workspace=ws,
        run_dir=tmp_path / "run",
        metrics=_make_metrics(bp),
        validation_report=report,
        output_dir=output_dir,
        seed=42,
        fixed_timestamp=_FIXED_TS,
    )


def test_package_builder_creates_zip(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    assert result.zip_path.is_file()
    assert result.zip_path.suffix == ".zip"
    assert result.zip_path.parent.name == "packages"


def test_zip_filename_format(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    name = result.zip_filename
    assert name.startswith("PAQ_ICBC_AR_")
    assert "BAJA" in name
    assert name.endswith(".zip")
    assert "20250115_103000" in name


def test_zip_contains_manifest(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    with zipfile.ZipFile(result.zip_path) as zf:
        assert "manifest.xml" in zf.namelist()


def test_zip_sha256_is_hex(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    assert len(result.zip_sha256) == 64
    assert all(c in "0123456789abcdef" for c in result.zip_sha256)


def test_result_json_written(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    assert result.result_path.is_file()
    data = json.loads(result.result_path.read_text(encoding="utf-8"))
    assert data["run_id"] == bp.run_id
    assert data["paquete"]["sha256"] == result.zip_sha256


def test_raises_on_validation_errors(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_error_report(bp), out)
    with pytest.raises(PackageBuildError):
        b.build()


def test_result_json_has_metrics(tmp_path):
    bp = _minimal_blueprint()
    out = tmp_path / "output"
    b = _builder(tmp_path, bp, _make_clean_report(bp), out)
    result = b.build()
    data = json.loads(result.result_path.read_text(encoding="utf-8"))
    assert "metrics" in data
    assert "inventory" in data
    assert "validation" in data
    # paquete anidado con ruta, sha256, tamanio_bytes
    paquete = data["paquete"]
    assert "ruta" in paquete
    assert "sha256" in paquete
    assert "tamanio_bytes" in paquete
    assert paquete["tamanio_bytes"] > 0
    # métricas con campos de clasificación
    metrics = data["metrics"]
    assert "complexity_requested" in metrics
    assert "complexity_calculated" in metrics
    assert "classification_matches" in metrics


def test_reproducible_with_fixed_timestamp(tmp_path):
    bp = _minimal_blueprint()
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    ws = _make_workspace(tmp_path, bp)
    registry = ArtifactRegistry(bp)
    report = _make_clean_report(bp)
    metrics = _make_metrics(bp)

    b1 = PackageBuilder(
        blueprint=bp, registry=registry, workspace=ws, run_dir=tmp_path / "run1",
        metrics=metrics, validation_report=report, output_dir=out1,
        seed=42, fixed_timestamp=_FIXED_TS,
    )
    b2 = PackageBuilder(
        blueprint=bp, registry=registry, workspace=ws, run_dir=tmp_path / "run2",
        metrics=metrics, validation_report=report, output_dir=out2,
        seed=42, fixed_timestamp=_FIXED_TS,
    )
    r1 = b1.build()
    r2 = b2.build()
    assert r1.zip_filename == r2.zip_filename
