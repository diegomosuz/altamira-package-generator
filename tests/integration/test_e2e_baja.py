"""Test e2e BAJA — generación completa con fixtures, sin LLM real."""

import json
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import get_settings

BAJA_BP = Path("tests/fixtures/blueprints/prestamos_baja.json")
BAJA_SEMANTIC = Path("tests/fixtures/semantic/prestamos_baja")


@pytest.fixture(autouse=True)
def _clear_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def runner():
    return CliRunner()


def _invoke_baja(runner, tmp_path, monkeypatch):
    """Invoca generate BAJA con output en tmp_path."""
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    out = tmp_path / "output"
    result = runner.invoke(
        app,
        [
            "generate",
            "--complexity", "BAJA",
            "--unit", "Prestamos",
            "--seed", "42",
            "--blueprint-file", str(BAJA_BP),
            "--semantic-fixtures", str(BAJA_SEMANTIC),
            "--output", str(out),
        ],
    )
    return result, out


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_generates_zip(tmp_path, runner, monkeypatch):
    result, out = _invoke_baja(runner, tmp_path, monkeypatch)
    assert result.exit_code == 0, result.output
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert len(zips) == 1


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_zip_in_packages_subdir(tmp_path, runner, monkeypatch):
    result, out = _invoke_baja(runner, tmp_path, monkeypatch)
    assert result.exit_code == 0, result.output
    pkg_dir = out / "packages"
    assert pkg_dir.is_dir(), "No existe output/packages/"
    zips = list(pkg_dir.glob("PAQ_ICBC_AR_*.zip"))
    assert len(zips) == 1


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_workspace_in_output_dir(tmp_path, runner, monkeypatch):
    result, out = _invoke_baja(runner, tmp_path, monkeypatch)
    assert result.exit_code == 0, result.output
    ws_root = out / "workspace"
    assert ws_root.is_dir(), "No existe output/workspace/"
    # Debe haber exactamente un subdirectorio (run_id)
    subdirs = [d for d in ws_root.iterdir() if d.is_dir()]
    assert len(subdirs) == 1


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_zip_contains_manifest(tmp_path, runner, monkeypatch):
    _, out = _invoke_baja(runner, tmp_path, monkeypatch)
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert zips, "No ZIP generado"
    with zipfile.ZipFile(zips[0]) as zf:
        assert "manifest.xml" in zf.namelist()


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_result_json_exists(tmp_path, runner, monkeypatch):
    _, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    assert result_jsons, "result.json no encontrado"


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_sha256_in_result(tmp_path, runner, monkeypatch):
    _, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    if not result_jsons:
        pytest.skip("result.json no encontrado")
    data = json.loads(result_jsons[0].read_text(encoding="utf-8"))
    sha = data.get("paquete", {}).get("sha256", "")
    assert len(sha) == 64, f"SHA-256 inválido: {sha!r}"


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_result_json_has_zip_path(tmp_path, runner, monkeypatch):
    _, out = _invoke_baja(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    if not result_jsons:
        pytest.skip("result.json no encontrado")
    data = json.loads(result_jsons[0].read_text(encoding="utf-8"))
    ruta = data.get("paquete", {}).get("ruta", "")
    assert "packages" in ruta or "PAQ_" in ruta


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_result_json_classification_matches(tmp_path, runner, monkeypatch):
    _, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    runs_dir = tmp_path / "runs"
    result_jsons = list(runs_dir.rglob("result.json"))
    if not result_jsons:
        pytest.skip("result.json no encontrado")
    data = json.loads(result_jsons[0].read_text(encoding="utf-8"))
    metrics = data.get("metrics", {})
    assert "complexity_requested" in metrics
    assert "complexity_calculated" in metrics
    assert "classification_matches" in metrics


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_zip_validates_cleanly(tmp_path, runner, monkeypatch):
    gen_result, out = _invoke_baja(runner, tmp_path, monkeypatch)
    assert gen_result.exit_code == 0, gen_result.output
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert zips
    val_result = runner.invoke(app, ["validate", str(zips[0])])
    assert val_result.exit_code == 0, val_result.output


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_inspect_shows_metadata(tmp_path, runner, monkeypatch):
    gen_result, out = _invoke_baja(runner, tmp_path, monkeypatch)
    assert gen_result.exit_code == 0, gen_result.output
    zips = list((out / "packages").glob("PAQ_ICBC_AR_*.zip"))
    assert zips
    insp_result = runner.invoke(app, ["inspect", str(zips[0])])
    assert insp_result.exit_code == 0, insp_result.output
    assert "BAJA" in insp_result.output or "Prestamos" in insp_result.output


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_output_mentions_sha256(tmp_path, runner, monkeypatch):
    result, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    assert "SHA-256" in result.output or "sha256" in result.output.lower()


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_output_shows_initial_and_final_metrics(tmp_path, runner, monkeypatch):
    result, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    assert result.exit_code == 0, result.output
    assert "Métricas iniciales" in result.output
    assert "Métricas finales" in result.output


@pytest.mark.skipif(
    not BAJA_BP.exists() or not BAJA_SEMANTIC.exists(),
    reason="fixtures BAJA no disponibles",
)
def test_e2e_baja_output_no_partial_message(tmp_path, runner, monkeypatch):
    result, _ = _invoke_baja(runner, tmp_path, monkeypatch)
    assert "Generación parcial" not in result.output
