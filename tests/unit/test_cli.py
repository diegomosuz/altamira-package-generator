"""Pruebas unitarias de la CLI de Altamira Gen."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from altamira_gen.cli import app

runner = CliRunner()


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
    result = runner.invoke(app, ["generate", "--complexity", "BAJA", "--unit", "Préstamos"])
    assert result.exit_code == 0
    assert "Generación iniciada" in result.output
    assert "BAJA" in result.output
    assert "Préstamos" in result.output


def test_generate_all_complexity_levels() -> None:
    for level in ["BAJA", "MEDIA", "ALTA", "MUY_ALTA"]:
        result = runner.invoke(
            app, ["generate", "--complexity", level, "--unit", "Cuentas"]
        )
        assert result.exit_code == 0, f"Falló para complejidad {level}: {result.output}"
        assert level in result.output


def test_generate_with_seed() -> None:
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
    result = runner.invoke(
        app,
        ["generate", "--complexity", "BAJA", "--unit", "Préstamos", "--module-code", "PRE"],
    )
    assert result.exit_code == 0
    assert "PRE" in result.output


def test_generate_with_blueprint_file(tmp_path: Path) -> None:
    bp = tmp_path / "blueprint.json"
    bp.write_text("{}")
    result = runner.invoke(
        app,
        [
            "generate",
            "--complexity",
            "BAJA",
            "--unit",
            "Préstamos",
            "--blueprint-file",
            str(bp),
        ],
    )
    assert result.exit_code == 0
    assert "blueprint" in result.output.lower()


def test_generate_does_not_expose_seed_as_key() -> None:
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
    dummy = tmp_path / "paquete.zip"
    dummy.write_bytes(b"PK")  # ZIP mínimo falso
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
    dummy = tmp_path / "paquete.zip"
    dummy.write_bytes(b"PK")
    result = runner.invoke(app, ["inspect", str(dummy)])
    assert result.exit_code == 0
    assert str(dummy) in result.output


# ---------------------------------------------------------------------------
# providers
# ---------------------------------------------------------------------------


def test_providers_shows_provider_info() -> None:
    result = runner.invoke(app, ["providers"])
    assert result.exit_code == 0
    assert "Proveedor activo" in result.output
    assert "Timeout" in result.output
    assert "API Key" in result.output


def test_providers_does_not_expose_raw_keys() -> None:
    mock_cfg = MagicMock()
    mock_cfg.llm_provider.value = "openai"
    mock_cfg.llm_timeout_seconds = 120
    mock_cfg.llm_max_retries = 3
    mock_cfg.openai_model = "gpt-4o"
    mock_cfg.openai_api_key = "sk-supersecretkey123456"
    mock_cfg.pwc_genai_model = "openai.gpt-4o-2024-11-20"
    mock_cfg.pwc_genai_base_url = ""
    mock_cfg.pwc_genai_api_key = ""

    with patch("altamira_gen.cli.get_settings", return_value=mock_cfg):
        result = runner.invoke(app, ["providers"])

    assert result.exit_code == 0
    assert "sk-supersecretkey123456" not in result.output
    assert "configurada" in result.output


def test_providers_no_keys_configured() -> None:
    mock_cfg = MagicMock()
    mock_cfg.llm_provider.value = "openai"
    mock_cfg.llm_timeout_seconds = 30
    mock_cfg.llm_max_retries = 1
    mock_cfg.openai_model = "gpt-4o-mini"
    mock_cfg.openai_api_key = ""
    mock_cfg.pwc_genai_model = "openai.gpt-4o-2024-11-20"
    mock_cfg.pwc_genai_base_url = ""
    mock_cfg.pwc_genai_api_key = ""

    with patch("altamira_gen.cli.get_settings", return_value=mock_cfg):
        result = runner.invoke(app, ["providers"])

    assert result.exit_code == 0
    assert "no configurada" in result.output


# ---------------------------------------------------------------------------
# Comando raíz sin argumentos
# ---------------------------------------------------------------------------


def test_app_no_args_shows_help() -> None:
    result = runner.invoke(app, [])
    # Sin argumentos muestra el help (exit 0 con typer no_args_is_help)
    assert "generate" in result.output or result.exit_code in (0, 2)
