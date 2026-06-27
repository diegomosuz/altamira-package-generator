"""Pruebas unitarias de la CLI de Altamira Gen."""

import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ArtifactCounts, ComplexityLevel


def _make_valid_zip(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "manifest.xml",
            '<?xml version="1.0"?>'
            "<paquete>"
            "<metadata>"
            "<run_id>r1</run_id>"
            "<complejidad>BAJA</complejidad>"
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
    return path

runner = CliRunner()

# ---------------------------------------------------------------------------
# Helper: blueprint falso mínimo para mockear FunctionalPlanner
# ---------------------------------------------------------------------------

_FAKE_COUNTS = ArtifactCounts(
    num_systems=1,
    programs_per_system=[2],
    copybooks_per_system=[1],
    num_tables=2,
    num_jobs=1,
    num_procs=0,
    num_bms_maps=0,
    num_online_flows=0,
    num_batch_flows=1,
    num_rules=3,
)

_FAKE_BLUEPRINT = PackageBlueprint(
    id="bp-test-cli-001",
    run_id="run-test-cli-001",
    complexity=ComplexityLevel.BAJA,
    unit_name="Préstamos",
    module_code="PRE",
    counts=_FAKE_COUNTS,
)


def _patch_planner(blueprint: PackageBlueprint = _FAKE_BLUEPRINT):
    """Patch FunctionalPlanner en el módulo cli para evitar llamadas LLM."""
    mock_planner = MagicMock()
    mock_planner.create_blueprint.return_value = blueprint
    mock_planner.load_blueprint_from_file.return_value = blueprint
    return patch("altamira_gen.cli.FunctionalPlanner", return_value=mock_planner)


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------


def test_generate_requires_complexity() -> None:
    result = runner.invoke(app, ["generate", "--unit", "Préstamos"])
    assert result.exit_code != 0


def test_generate_requires_unit() -> None:
    result = runner.invoke(app, ["generate", "--complexity", "BAJA"])
    assert result.exit_code != 0


def test_generate_baja_success() -> None:
    with _patch_planner():
        result = runner.invoke(app, ["generate", "--complexity", "BAJA", "--unit", "Préstamos"])
    assert result.exit_code == 0
    assert "Generación iniciada" in result.output
    assert "BAJA" in result.output
    assert "Préstamos" in result.output


def test_generate_all_complexity_levels() -> None:
    for level in ["BAJA", "MEDIA", "ALTA", "MUY_ALTA"]:
        bp = PackageBlueprint(
            id="bp-test", run_id="run-test",
            complexity=ComplexityLevel(level), unit_name="Cuentas", module_code="CUE",
            counts=_FAKE_COUNTS,
        )
        with _patch_planner(bp):
            result = runner.invoke(
                app, ["generate", "--complexity", level, "--unit", "Cuentas"]
            )
        assert result.exit_code == 0, f"Falló para complejidad {level}: {result.output}"
        assert level in result.output


def test_generate_with_seed() -> None:
    with _patch_planner():
        result = runner.invoke(
            app, ["generate", "--complexity", "MEDIA", "--unit", "Cajas", "--seed", "42"]
        )
    assert result.exit_code == 0
    assert "seed=42" in result.output


def test_generate_invalid_complexity() -> None:
    result = runner.invoke(
        app, ["generate", "--complexity", "INVALIDA", "--unit", "Préstamos"]
    )
    assert result.exit_code != 0


def test_generate_with_module_code() -> None:
    with _patch_planner():
        result = runner.invoke(
            app,
            ["generate", "--complexity", "BAJA", "--unit", "Préstamos", "--module-code", "PRE"],
        )
    assert result.exit_code == 0
    assert "PRE" in result.output


def test_generate_with_blueprint_file(tmp_path: Path) -> None:
    # Usa el fixture real para que PackageBlueprint.model_validate_json no falle
    fixture = (
        Path(__file__).parents[1] / "fixtures" / "blueprints" / "prestamos_baja.json"
    )
    with _patch_planner():
        result = runner.invoke(
            app,
            [
                "generate",
                "--complexity",
                "BAJA",
                "--unit",
                "Préstamos",
                "--blueprint-file",
                str(fixture),
            ],
        )
    assert result.exit_code == 0
    assert "blueprint" in result.output.lower()


def test_generate_does_not_expose_seed_as_key() -> None:
    with _patch_planner():
        result = runner.invoke(
            app, ["generate", "--complexity", "BAJA", "--unit", "Test", "--seed", "99999"]
        )
    assert result.exit_code == 0
    assert "sk-" not in result.output


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def test_validate_missing_argument() -> None:
    result = runner.invoke(app, ["validate"])
    assert result.exit_code != 0


def test_validate_nonexistent_path() -> None:
    result = runner.invoke(app, ["validate", "/ruta/que/no/existe.zip"])
    assert result.exit_code != 0


def test_validate_existing_path(tmp_path: Path) -> None:
    dummy = _make_valid_zip(tmp_path / "paquete.zip")
    result = runner.invoke(app, ["validate", str(dummy)])
    assert result.exit_code == 0
    assert str(dummy) in result.output


# ---------------------------------------------------------------------------
# inspect
# ---------------------------------------------------------------------------


def test_inspect_missing_argument() -> None:
    result = runner.invoke(app, ["inspect"])
    assert result.exit_code != 0


def test_inspect_nonexistent_path() -> None:
    result = runner.invoke(app, ["inspect", "/ruta/que/no/existe"])
    assert result.exit_code != 0


def test_inspect_existing_path(tmp_path: Path) -> None:
    dummy = _make_valid_zip(tmp_path / "paquete.zip")
    result = runner.invoke(app, ["inspect", str(dummy)])
    assert result.exit_code == 0
    assert str(dummy) in result.output


# ---------------------------------------------------------------------------
# providers
# ---------------------------------------------------------------------------

_FAKE_STATUS_OPENAI_READY = {
    "active": "openai",
    "timeout_seconds": 120,
    "max_retries": 3,
    "openai": {
        "model": "gpt-4o",
        "ready": True,
        "key_configured": True,
    },
    "pwc_gateway": {
        "model": "openai.gpt-4o-2024-11-20",
        "base_url_sanitized": "(no configurada)",
        "ready": False,
        "key_configured": False,
        "url_configured": False,
    },
}

_FAKE_STATUS_NO_KEYS = {
    "active": "openai",
    "timeout_seconds": 30,
    "max_retries": 1,
    "openai": {
        "model": "gpt-4o-mini",
        "ready": False,
        "key_configured": False,
    },
    "pwc_gateway": {
        "model": "openai.gpt-4o-2024-11-20",
        "base_url_sanitized": "(no configurada)",
        "ready": False,
        "key_configured": False,
        "url_configured": False,
    },
}


def _mock_providers(status: dict) -> "tuple[Any, Any]":
    """Helper: retorna dos patches para aislar el comando providers."""
    p_get = patch("altamira_gen.cli.get_settings")
    p_status = patch("altamira_gen.cli.provider_status", return_value=status)
    return p_get, p_status


def test_providers_shows_provider_info() -> None:
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_OPENAI_READY
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "Proveedor activo" in result.output
    assert "Timeout" in result.output
    assert "API Key" in result.output


def test_providers_shows_ready_label_when_configured() -> None:
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_OPENAI_READY
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "lista" in result.output


def test_providers_shows_incomplete_when_key_missing() -> None:
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_NO_KEYS
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "INCOMPLETA" in result.output


def test_providers_shows_sanitized_url() -> None:
    status = {**_FAKE_STATUS_OPENAI_READY}
    status["pwc_gateway"] = {
        "model": "openai.gpt-4o",
        "base_url_sanitized": "https://gateway.pwc.example.com",
        "ready": True,
        "key_configured": True,
        "url_configured": True,
    }
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=status
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "https://gateway.pwc.example.com" in result.output
    # No debe mostrar rutas ni tokens en la URL
    assert "/v1" not in result.output


def test_providers_does_not_expose_raw_keys() -> None:
    # Con clave configurada el output debe mostrar asteriscos, nunca el valor real
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_OPENAI_READY
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "sk-" not in result.output
    assert "configurada" in result.output


def test_providers_no_keys_configured() -> None:
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_NO_KEYS
    ):
        result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "no configurada" in result.output


def test_providers_does_not_call_openai_api() -> None:
    """El comando providers nunca debe instanciar un proveedor LLM real."""
    with patch("altamira_gen.cli.get_settings"), patch(
        "altamira_gen.cli.provider_status", return_value=_FAKE_STATUS_NO_KEYS
    ) as mock_status, patch("altamira_gen.llm.openai_provider.openai.OpenAI") as mock_oai:
        runner.invoke(app, ["providers"])
    mock_oai.assert_not_called()
    mock_status.assert_called_once()


# ---------------------------------------------------------------------------
# Comando raíz sin argumentos
# ---------------------------------------------------------------------------


def test_app_no_args_shows_help() -> None:
    result = runner.invoke(app, [])
    # Sin argumentos muestra el help (exit 0 con typer no_args_is_help)
    assert "generate" in result.output or result.exit_code in (0, 2)
