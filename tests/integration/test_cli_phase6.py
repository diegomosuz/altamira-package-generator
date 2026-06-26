"""Integración: CLI generate con Fase 6 — métricas y metrics.json."""

import json
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import Settings, get_settings

runner = CliRunner()

FIXTURE_BP = Path(__file__).parents[1] / "fixtures" / "blueprints" / "prestamos_baja.json"
FIXTURE_SEM = Path(__file__).parents[1] / "fixtures" / "semantic" / "prestamos_baja"


def _invoke_phase6(tmp_path: Path) -> tuple:
    """Invoca generate con blueprint + semantic-fixtures → runs Phase 5 + 6."""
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
    with patch("altamira_gen.cli.get_settings", return_value=fake_settings):
        result = runner.invoke(app, args)
    runs_dir = tmp_path / "runs"
    return result, runs_dir


def _find_run_dir(runs_dir: Path) -> Path:
    run_dirs = list(runs_dir.iterdir())
    assert len(run_dirs) == 1
    return run_dirs[0]


# ---------------------------------------------------------------------------
# Exit code y mensajes Fase 6
# ---------------------------------------------------------------------------


def test_phase6_exits_zero(tmp_path: Path) -> None:
    result, _ = _invoke_phase6(tmp_path)
    assert result.exit_code == 0, f"Exit code != 0:\n{result.output}"


def test_phase6_prints_metrics_line(tmp_path: Path) -> None:
    result, _ = _invoke_phase6(tmp_path)
    assert "Métricas iniciales:" in result.output


def test_phase6_prints_expansion_line(tmp_path: Path) -> None:
    result, _ = _invoke_phase6(tmp_path)
    assert "Expansión:" in result.output


def test_phase6_prints_metrics_json_path(tmp_path: Path) -> None:
    result, _ = _invoke_phase6(tmp_path)
    assert "metrics.json" in result.output


# ---------------------------------------------------------------------------
# Archivos generados por Fase 6
# ---------------------------------------------------------------------------


def test_metrics_json_created(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase6(tmp_path)
    run_dir = _find_run_dir(runs_dir)
    metrics_file = run_dir / "metrics.json"
    assert metrics_file.exists(), f"metrics.json no existe: {metrics_file}"


def test_metrics_json_valid_structure(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase6(tmp_path)
    run_dir = _find_run_dir(runs_dir)
    data = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))

    assert "blueprint_id" in data
    assert "run_id" in data
    assert "total_programs" in data
    assert "total_business_loc" in data
    assert "systems" in data
    assert data["total_programs"] == 3


def test_metrics_json_has_systems(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase6(tmp_path)
    run_dir = _find_run_dir(runs_dir)
    data = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    assert len(data["systems"]) >= 1
    system = data["systems"][0]
    assert "programs" in system
    assert len(system["programs"]) >= 1


def test_metrics_iteration_files_created(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase6(tmp_path)
    run_dir = _find_run_dir(runs_dir)
    # Si hubo expansión, deben existir archivos de iteración
    metrics_dir = run_dir / "metrics"
    if metrics_dir.exists():
        iter_files = list(metrics_dir.glob("iteration-*.json"))
        # Puede ser 0 si no hubo expansión; validar formato si existen
        for f in iter_files:
            data = json.loads(f.read_text(encoding="utf-8"))
            assert "total_programs" in data


def test_program_metrics_have_required_fields(tmp_path: Path) -> None:
    _, runs_dir = _invoke_phase6(tmp_path)
    run_dir = _find_run_dir(runs_dir)
    data = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    for sys in data["systems"]:
        for prog in sys["programs"]:
            assert "program_id" in prog
            assert "physical_loc" in prog
            assert "business_loc" in prog
            assert "cyclomatic" in prog
            assert "coupling" in prog
            assert "loc_status" in prog
