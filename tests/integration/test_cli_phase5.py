"""Integración: CLI generate con --blueprint-file y --semantic-fixtures."""

from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import Settings, get_settings

runner = CliRunner()

FIXTURE_BP = Path(__file__).parents[1] / "fixtures" / "blueprints" / "prestamos_baja.json"
FIXTURE_SEM = Path(__file__).parents[1] / "fixtures" / "semantic" / "prestamos_baja"


def _invoke_phase5(tmp_path: Path, extra_args: list[str] | None = None) -> tuple:
    """Invoca generate con blueprint + semantic-fixtures apuntando a tmp_path/runs."""
    # Patch get_settings para usar un runs_dir temporal
    fake_settings = Settings(
        altamira_gen_runs_dir=str(tmp_path / "runs"),
        altamira_gen_output_dir=str(tmp_path / "output"),
    )
    get_settings.cache_clear()
    args = [
        "generate",
        "--complexity", "BAJA",
        "--unit", "Prestamos",
        "--seed", "123",
        "--blueprint-file", str(FIXTURE_BP),
        "--semantic-fixtures", str(FIXTURE_SEM),
        "--output", str(tmp_path / "output"),
    ]
    if extra_args:
        args.extend(extra_args)
    with patch("altamira_gen.cli.get_settings", return_value=fake_settings):
        result = runner.invoke(app, args)
    return result, tmp_path / "runs"


# ---------------------------------------------------------------------------
# Exit code y salida
# ---------------------------------------------------------------------------


def test_phase5_exits_zero(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert result.exit_code == 0, f"Exit code != 0:\n{result.output}"


def test_phase5_output_registry_built(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert "Registry construido" in result.output


def test_phase5_output_semantic_models_count(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert "Modelos semánticos cargados: 3" in result.output


def test_phase5_output_artifacts_rendered(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert "Artefactos renderizados:" in result.output


def test_phase5_output_workspace_path(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert "Workspace:" in result.output


def test_phase5_output_completed(tmp_path: Path) -> None:
    result, _ = _invoke_phase5(tmp_path)
    assert "Generación parcial Fase 5 completada" in result.output


# ---------------------------------------------------------------------------
# Estructura del workspace
# ---------------------------------------------------------------------------


def _find_workspace(runs_dir: Path) -> Path:
    run_dirs = list(runs_dir.iterdir())
    assert len(run_dirs) == 1, f"Se esperaba un run_dir, se encontraron: {run_dirs}"
    return run_dirs[0] / "workspace"


def test_phase5_workspace_created(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    assert ws.exists(), f"Workspace no existe: {ws}"


def test_phase5_layer_01_codigo(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    assert (ws / "01-codigo").is_dir()


def test_phase5_layer_02_parametria(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    assert (ws / "02-parametria").is_dir()


def test_phase5_layer_03_repositorio(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    assert (ws / "03-repositorio").is_dir()


def test_phase5_layer_04_batch(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    assert (ws / "04-batch").is_dir()


# ---------------------------------------------------------------------------
# Artefactos generados
# ---------------------------------------------------------------------------


def test_phase5_cobol_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    cobol_files = list((ws / "01-codigo" / "cobol").glob("*.cbl"))
    assert len(cobol_files) == 3, f"Se esperaban 3 .cbl, se encontraron: {cobol_files}"


def test_phase5_copybook_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    cb_files = list((ws / "01-codigo" / "copybooks").glob("*.cpy"))
    assert len(cb_files) == 2, f"Se esperaban 2 .cpy de copybooks: {cb_files}"


def test_phase5_ddl_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    ddl_files = list((ws / "02-parametria" / "ddl").glob("*.sql"))
    assert len(ddl_files) == 4, f"Se esperaban 4 .sql: {ddl_files}"


def test_phase5_snapshot_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    csv_files = list((ws / "02-parametria" / "snapshots").glob("*.csv"))
    assert len(csv_files) == 4, f"Se esperaban 4 .csv: {csv_files}"


def test_phase5_dclgen_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    dclgen_files = list((ws / "01-codigo" / "dclgen").glob("*.cpy"))
    assert len(dclgen_files) == 4, f"Se esperaban 4 DCLGEN: {dclgen_files}"


def test_phase5_jcl_files_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    jcl_files = list((ws / "01-codigo" / "jcl").glob("*.jcl"))
    assert len(jcl_files) == 2, f"Se esperaban 2 .jcl: {jcl_files}"


def test_phase5_validaciones_xml_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    val_files = list((ws / "03-repositorio" / "validaciones").glob("*.xml"))
    # prestamos_baja tiene 1 regla con xml_validation_id
    assert len(val_files) == 1, f"Se esperaba 1 XML de validación: {val_files}"


def test_phase5_controlm_xml_exist(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    ctm_files = list((ws / "04-batch" / "controlm").glob("*.xml"))
    assert len(ctm_files) == 2, f"Se esperaban 2 Control-M: {ctm_files}"


def test_phase5_mapeo_componentes_exists(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    mapeo = ws / "03-repositorio" / "mapeo-componentes.xml"
    assert mapeo.exists(), f"mapeo-componentes.xml no existe: {mapeo}"


def test_phase5_mapeo_componentes_well_formed(tmp_path: Path) -> None:
    from xml.etree import ElementTree as ET
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    mapeo = ws / "03-repositorio" / "mapeo-componentes.xml"
    ET.parse(str(mapeo))  # lanza si no está bien formado


def test_phase5_registry_json_exists(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    run_dirs = list(runs_dir.iterdir())
    assert len(run_dirs) == 1
    registry_file = run_dirs[0] / "registry.json"
    assert registry_file.exists(), f"registry.json no existe: {registry_file}"


def test_phase5_registry_json_has_counts(tmp_path: Path) -> None:
    import json
    _, runs_dir = _invoke_phase5(tmp_path)
    run_dirs = list(runs_dir.iterdir())
    data = json.loads((run_dirs[0] / "registry.json").read_text(encoding="utf-8"))
    assert "counts_by_type" in data
    assert "PROGRAM" in data["counts_by_type"]
    assert data["counts_by_type"]["PROGRAM"] == 3


# ---------------------------------------------------------------------------
# Sin ZIP
# ---------------------------------------------------------------------------


def test_phase5_no_zip_created(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    zips = list(runs_dir.rglob("*.zip"))
    assert len(zips) == 0, f"No debe haber ZIPs en fase 5: {zips}"


# ---------------------------------------------------------------------------
# Sin llamadas LLM
# ---------------------------------------------------------------------------


def test_phase5_no_llm_calls(tmp_path: Path) -> None:
    """Verifica que create_provider no es invocado cuando se usa blueprint_file."""
    fake_settings = Settings(
        altamira_gen_runs_dir=str(tmp_path / "runs"),
        altamira_gen_output_dir=str(tmp_path / "output"),
    )
    get_settings.cache_clear()
    with patch("altamira_gen.cli.get_settings", return_value=fake_settings):
        with patch("altamira_gen.cli.create_provider") as mock_create:
            result = runner.invoke(app, [
                "generate",
                "--complexity", "BAJA",
                "--unit", "Prestamos",
                "--seed", "123",
                "--blueprint-file", str(FIXTURE_BP),
                "--semantic-fixtures", str(FIXTURE_SEM),
            ])
    assert result.exit_code == 0
    mock_create.assert_not_called()


# ---------------------------------------------------------------------------
# Error cuando falta fixture
# ---------------------------------------------------------------------------


def test_phase5_error_missing_fixture(tmp_path: Path) -> None:
    """Error claro cuando falta un PGM-NNN.json para un programa del blueprint."""
    empty_fixtures = tmp_path / "empty_fixtures"
    empty_fixtures.mkdir()
    fake_settings = Settings(
        altamira_gen_runs_dir=str(tmp_path / "runs"),
    )
    get_settings.cache_clear()
    with patch("altamira_gen.cli.get_settings", return_value=fake_settings):
        result = runner.invoke(app, [
            "generate",
            "--complexity", "BAJA",
            "--unit", "Prestamos",
            "--blueprint-file", str(FIXTURE_BP),
            "--semantic-fixtures", str(empty_fixtures),
        ])
    assert result.exit_code != 0


def test_phase5_error_extra_fixture(tmp_path: Path) -> None:
    """Error cuando hay un fixture que no corresponde a ningún programa."""
    import shutil
    mixed_fixtures = tmp_path / "mixed_fixtures"
    shutil.copytree(FIXTURE_SEM, mixed_fixtures)
    # Agregar un fixture extra que no existe en el blueprint
    (mixed_fixtures / "PGM-EXTRA.json").write_text('{"program_id": "PGM-EXTRA"}')
    fake_settings = Settings(
        altamira_gen_runs_dir=str(tmp_path / "runs"),
    )
    get_settings.cache_clear()
    with patch("altamira_gen.cli.get_settings", return_value=fake_settings):
        result = runner.invoke(app, [
            "generate",
            "--complexity", "BAJA",
            "--unit", "Prestamos",
            "--blueprint-file", str(FIXTURE_BP),
            "--semantic-fixtures", str(mixed_fixtures),
        ])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# COBOL: límite 72 columnas
# ---------------------------------------------------------------------------


def test_phase5_no_cobol_line_exceeds_72(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    for cbl in (ws / "01-codigo" / "cobol").glob("*.cbl"):
        for i, line in enumerate(cbl.read_text(encoding="utf-8").splitlines(), 1):
            assert len(line) <= 72, f"{cbl.name} línea {i}: {len(line)} cols > 72"


# ---------------------------------------------------------------------------
# XML bien formados
# ---------------------------------------------------------------------------


def test_phase5_all_xml_well_formed(tmp_path: Path) -> None:
    from xml.etree import ElementTree as ET
    _, runs_dir = _invoke_phase5(tmp_path)
    ws = _find_workspace(runs_dir)
    for xml_file in ws.rglob("*.xml"):
        try:
            ET.parse(str(xml_file))
        except Exception as exc:
            pytest.fail(f"XML mal formado {xml_file.name}: {exc}")
