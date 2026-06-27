"""Tests de integración para Fase 8 — validate <zip> e inspect <zip> vía CLI."""

import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import get_settings


@pytest.fixture(autouse=True)
def _clear_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def runner():
    return CliRunner()


def _make_valid_zip(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "manifest.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<paquete>"
            "<metadata>"
            "<run_id>run-test-001</run_id>"
            "<generado_en>2026-01-01T00:00:00+00:00</generado_en>"
            "<complejidad>BAJA</complejidad>"
            "<unidad>Test</unidad>"
            "<modulo>TST</modulo>"
            "<version_generador>dev</version_generador>"
            "<seed>42</seed>"
            "</metadata>"
            "<metricas>"
            "<total_loc>10000</total_loc>"
            "<ciclomatica_mediana>8.00</ciclomatica_mediana>"
            "<acoplamiento_total>15</acoplamiento_total>"
            "<total_programas>3</total_programas>"
            "<total_copybooks>4</total_copybooks>"
            "<total_tablas>2</total_tablas>"
            "<clasificacion>BAJA</clasificacion>"
            "</metricas>"
            "</paquete>",
        )
        zf.writestr("01-codigo/cobol/TSTP001.cbl", "IDENTIFICATION DIVISION.\n")
    return path


def _make_invalid_zip(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("01-codigo/foo.cbl", "content")
    return path


# ---------------------------------------------------------------------------
# Tests del comando validate con ZIP
# ---------------------------------------------------------------------------


def test_validate_zip_valid_exits_0(tmp_path, runner):
    z = _make_valid_zip(tmp_path / "PAQ_TEST.zip")
    result = runner.invoke(app, ["validate", str(z)])
    assert result.exit_code == 0, result.output


def test_validate_zip_no_manifest_exits_1(tmp_path, runner):
    z = _make_invalid_zip(tmp_path / "PAQ_BAD.zip")
    result = runner.invoke(app, ["validate", str(z)])
    assert result.exit_code == 1


def test_validate_zip_bad_xml_exits_1(tmp_path, runner):
    path = tmp_path / "PAQ_BAD2.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("manifest.xml", "<unclosed>")
    result = runner.invoke(app, ["validate", str(path)])
    assert result.exit_code == 1


def test_validate_zip_shows_metadata(tmp_path, runner):
    z = _make_valid_zip(tmp_path / "PAQ_TEST.zip")
    result = runner.invoke(app, ["validate", str(z)])
    assert "run_id" in result.output or "run-test-001" in result.output


# ---------------------------------------------------------------------------
# Tests del comando inspect
# ---------------------------------------------------------------------------


def test_inspect_zip_exits_0(tmp_path, runner):
    z = _make_valid_zip(tmp_path / "PAQ_TEST.zip")
    result = runner.invoke(app, ["inspect", str(z)])
    assert result.exit_code == 0, result.output


def test_inspect_zip_shows_file_count(tmp_path, runner):
    z = _make_valid_zip(tmp_path / "PAQ_TEST.zip")
    result = runner.invoke(app, ["inspect", str(z)])
    # La salida debe mencionar archivos en el ZIP
    assert "manifest.xml" in result.output


def test_inspect_zip_no_manifest_exits_1(tmp_path, runner):
    z = _make_invalid_zip(tmp_path / "PAQ_BAD.zip")
    result = runner.invoke(app, ["inspect", str(z)])
    assert result.exit_code == 1


def test_inspect_zip_shows_metadata_fields(tmp_path, runner):
    z = _make_valid_zip(tmp_path / "PAQ_TEST.zip")
    result = runner.invoke(app, ["inspect", str(z)])
    assert "BAJA" in result.output or "complejidad" in result.output
