"""Test e2e MEDIA — generación completa con fixtures, sin LLM real."""

import json
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import get_settings

MEDIA_BP = Path("tests/fixtures/blueprints/cuentas_media.json")
MEDIA_SEMANTIC = Path("tests/fixtures/semantic/cuentas_media")


@pytest.fixture(autouse=True)
def _clear_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def runner():
    return CliRunner()


def _invoke_media(runner, tmp_path, monkeypatch):
    """Invoca generate MEDIA con output en tmp_path."""
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    out = tmp_path / "output"
    result = runner.invoke(
        app,
        [
            "generate",
            "--complexity", "MEDIA",
            "--unit", "Cuentas",
            "--seed", "99",
            "--blueprint-file", str(MEDIA_BP),
            "--semantic-fixtures", str(MEDIA_SEMANTIC),
            "--output", str(out),
        ],
    )
    return result, out


@pytest.mark.skipif(
    not MEDIA_BP.exists() or not MEDIA_SEMANTIC.exists(),
    reason="fixtures MEDIA no disponibles",
)
def test_e2e_media_generates_zip(tmp_path, runner, monkeypatch):
    result, out = _invoke_media(runner, tmp_path, monkeypatch)
    assert result.exit_code == 0, result.output
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert len(zips) == 1


@pytest.mark.skipif(
    not MEDIA_BP.exists() or not MEDIA_SEMANTIC.exists(),
    reason="fixtures MEDIA no disponibles",
)
def test_e2e_media_zip_contains_manifest(tmp_path, runner, monkeypatch):
    _, out = _invoke_media(runner, tmp_path, monkeypatch)
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert zips, "No ZIP generado"
    with zipfile.ZipFile(zips[0]) as zf:
        assert "manifest.xml" in zf.namelist()


@pytest.mark.skipif(
    not MEDIA_BP.exists() or not MEDIA_SEMANTIC.exists(),
    reason="fixtures MEDIA no disponibles",
)
def test_e2e_media_result_json_complexity(tmp_path, runner, monkeypatch):
    _, _ = _invoke_media(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    if not result_jsons:
        pytest.skip("result.json no encontrado")
    data = json.loads(result_jsons[0].read_text(encoding="utf-8"))
    assert data.get("complexity") in ("MEDIA", "BAJA", "ALTA")


@pytest.mark.skipif(
    not MEDIA_BP.exists() or not MEDIA_SEMANTIC.exists(),
    reason="fixtures MEDIA no disponibles",
)
def test_e2e_media_has_more_programs_than_baja(tmp_path, runner, monkeypatch):
    _, _ = _invoke_media(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    if not result_jsons:
        pytest.skip("result.json no encontrado")
    data = json.loads(result_jsons[0].read_text(encoding="utf-8"))
    metrics = data.get("metrics", {})
    assert metrics.get("total_programs", 0) >= 4


@pytest.mark.skipif(
    not MEDIA_BP.exists() or not MEDIA_SEMANTIC.exists(),
    reason="fixtures MEDIA no disponibles",
)
def test_e2e_media_zip_validates_cleanly(tmp_path, runner, monkeypatch):
    gen, out = _invoke_media(runner, tmp_path, monkeypatch)
    assert gen.exit_code == 0, gen.output
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert zips
    val = runner.invoke(app, ["validate", str(zips[0])])
    assert val.exit_code == 0, val.output
