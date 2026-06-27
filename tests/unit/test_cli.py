"""Pruebas unitarias de la CLI de Altamira Gen."""

import zipfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ArtifactCounts, ComplexityLevel

runner = CliRunner()

# ---------------------------------------------------------------------------
# Blueprint falso mínimo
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


def _patch_planner(blueprint: PackageBlueprint = _FAKE_BLUEPRINT) -> Any:
    """Patch FunctionalPlanner en el módulo cli para evitar llamadas LLM."""
    mock_planner = MagicMock()
    mock_planner.create_blueprint.return_value = blueprint
    mock_planner.load_blueprint_from_file.return_value = blueprint
    return patch("altamira_gen.cli.FunctionalPlanner", return_value=mock_planner)


@contextmanager
def _patch_pipeline(
    has_validation_errors: bool = False,
) -> Generator[dict[str, Any], None, None]:
    """
    Mockea las Fases 5-8 (Phase5Service, Phase6Service, RepairCoordinator, PackageBuilder)
    para aislar el comportamiento del comando generate sin ejecutar la pipeline real.
    """
    fake_ws = Path("/fake/workspace/run-test-cli-001")
    fake_zip = Path("/fake/output/packages/PAQ_TEST_BAJA.zip")
    fake_metrics = Path("/fake/runs/run-test-cli-001/metrics.json")

    p5_result = MagicMock()
    p5_result.workspace = fake_ws
    p5_result.artifact_counts = {"COBOL_PROGRAM": 2, "COPYBOOK": 1}
    p5_result.semantic_models_loaded = 2
    p5_result.total_artifacts = 3
    p5_result.built_models = {}

    p6_result = MagicMock()
    p6_result.initial_metrics.total_business_loc = 5000
    p6_result.initial_metrics.median_cyclomatic = 8.0
    p6_result.initial_metrics.total_coupling = 10
    p6_result.initial_metrics.package_classification.value = "BAJA"
    p6_result.iterations_run = 1
    p6_result.metrics.total_business_loc = 5000
    p6_result.metrics.median_cyclomatic = 8.0
    p6_result.metrics.total_coupling = 10
    p6_result.metrics.package_classification.value = "BAJA"
    p6_result.metrics_path = fake_metrics

    repair_out = MagicMock()
    repair_out.final_report.has_errors = has_validation_errors
    repair_out.final_report.error_count = 2 if has_validation_errors else 0
    repair_out.final_report.warning_count = 0
    repair_out.cycles_run = 1

    pkg_result = MagicMock()
    pkg_result.zip_path = fake_zip
    pkg_result.zip_sha256 = "abc123deadbeef"
    pkg_result.result_path = Path("/fake/runs/run-test-cli-001/result.json")

    with (
        patch("altamira_gen.cli.Phase5Service") as mock_p5,
        patch("altamira_gen.cli.Phase6Service") as mock_p6,
        patch("altamira_gen.cli.ArtifactRegistry"),
        patch("altamira_gen.cli.RepairCoordinator") as mock_repair,
        patch("altamira_gen.cli.PackageBuilder") as mock_pkg,
    ):
        mock_p5.return_value.run.return_value = p5_result
        mock_p6.return_value.run.return_value = p6_result
        mock_repair.return_value.run.return_value = repair_out
        mock_pkg.return_value.build.return_value = pkg_result
        yield {
            "MockP5": mock_p5,
            "MockP6": mock_p6,
            "MockRepair": mock_repair,
            "MockPkg": mock_pkg,
            "p5_result": p5_result,
            "p6_result": p6_result,
            "repair_out": repair_out,
            "pkg_result": pkg_result,
            "zip_path": fake_zip,
        }


# ---------------------------------------------------------------------------
# Helpers para ZIP de validate/inspect
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# generate — argumentos requeridos
# ---------------------------------------------------------------------------


def test_generate_requires_complexity() -> None:
    result = runner.invoke(app, ["generate", "--unit", "Préstamos"])
    assert result.exit_code != 0


def test_generate_requires_unit() -> None:
    result = runner.invoke(app, ["generate", "--complexity", "BAJA"])
    assert result.exit_code != 0


def test_generate_invalid_complexity() -> None:
    result = runner.invoke(
        app, ["generate", "--complexity", "INVALIDA", "--unit", "Préstamos"]
    )
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# generate — pipeline completa (Fases 5-8 mockeadas)
# ---------------------------------------------------------------------------


def test_generate_baja_success() -> None:
    with _patch_planner(), _patch_pipeline():
        result = runner.invoke(app, ["generate", "--complexity", "BAJA", "--unit", "Préstamos"])
    assert result.exit_code == 0, result.output
    assert "Generación iniciada" in result.output
    assert "BAJA" in result.output
    assert "Préstamos" in result.output
    assert "Generación completada" in result.output


def test_generate_prints_zip_and_sha256() -> None:
    """El comando debe imprimir ZIP y SHA-256 tras completar exitosamente."""
    with _patch_planner(), _patch_pipeline() as ctx:
        result = runner.invoke(app, ["generate", "--complexity", "BAJA", "--unit", "Test"])
    assert result.exit_code == 0, result.output
    assert "ZIP" in result.output
    assert ctx["zip_path"].name in result.output or "PAQ_TEST" in result.output
    assert "SHA-256" in result.output or "abc123deadbeef" in result.output


def test_generate_all_complexity_levels() -> None:
    for level in ["BAJA", "MEDIA", "ALTA", "MUY_ALTA"]:
        bp = PackageBlueprint(
            id="bp-test",
            run_id="run-test",
            complexity=ComplexityLevel(level),
            unit_name="Cuentas",
            module_code="CUE",
            counts=_FAKE_COUNTS,
        )
        with _patch_planner(bp), _patch_pipeline():
            result = runner.invoke(
                app, ["generate", "--complexity", level, "--unit", "Cuentas"]
            )
        assert result.exit_code == 0, f"Falló para complejidad {level}: {result.output}"
        assert level in result.output


def test_generate_with_seed() -> None:
    with _patch_planner(), _patch_pipeline():
        result = runner.invoke(
            app, ["generate", "--complexity", "MEDIA", "--unit", "Cajas", "--seed", "42"]
        )
    assert result.exit_code == 0
    assert "seed=42" in result.output


def test_generate_with_module_code() -> None:
    with _patch_planner(), _patch_pipeline():
        result = runner.invoke(
            app,
            ["generate", "--complexity", "BAJA", "--unit", "Préstamos", "--module-code", "PRE"],
        )
    assert result.exit_code == 0
    assert "PRE" in result.output


def test_generate_with_blueprint_file(tmp_path: Path) -> None:
    fixture = (
        Path(__file__).parents[1] / "fixtures" / "blueprints" / "prestamos_baja.json"
    )
    with _patch_planner(), _patch_pipeline():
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
    with _patch_planner(), _patch_pipeline():
        result = runner.invoke(
            app, ["generate", "--complexity", "BAJA", "--unit", "Test", "--seed", "99999"]
        )
    assert result.exit_code == 0
    assert "sk-" not in result.output


# ---------------------------------------------------------------------------
# generate — flujo con proveedor equivalente a OpenAI (sin fixtures semánticos)
# ---------------------------------------------------------------------------


def test_generate_provider_mock_runs_full_pipeline() -> None:
    """Sin --semantic-fixtures el pipeline completo (Fases 5-8) debe ejecutarse."""
    with _patch_planner(), _patch_pipeline() as ctx:
        result = runner.invoke(
            app,
            [
                "generate",
                "--complexity", "BAJA",
                "--unit", "Préstamos",
                "--provider", "openai",
                "--seed", "123",
            ],
        )
    assert result.exit_code == 0, result.output
    # Verificar que Phase5, Phase6, RepairCoordinator y PackageBuilder fueron llamados
    ctx["MockP5"].return_value.run.assert_called_once()
    ctx["MockP6"].return_value.run.assert_called_once()
    ctx["MockRepair"].return_value.run.assert_called_once()
    ctx["MockPkg"].return_value.build.assert_called_once()
    assert "Generación completada" in result.output


def test_generate_provider_mock_no_semantic_fixtures_reaches_zip() -> None:
    """El branch sin --semantic-fixtures debe llegar a ZIP."""
    with _patch_planner(), _patch_pipeline() as ctx:
        result = runner.invoke(
            app,
            ["generate", "--complexity", "BAJA", "--unit", "Préstamos"],
        )
    assert result.exit_code == 0, result.output
    assert "ZIP" in result.output or str(ctx["zip_path"]) in result.output


def test_generate_output_dir_passed_to_package_builder(tmp_path: Path) -> None:
    """El --output pasado en CLI debe llegar a PackageBuilder."""
    out_dir = tmp_path / "myoutput"
    with _patch_planner(), _patch_pipeline() as ctx:
        result = runner.invoke(
            app,
            [
                "generate",
                "--complexity", "BAJA",
                "--unit", "Test",
                "--output", str(out_dir),
            ],
        )
    assert result.exit_code == 0, result.output
    # PackageBuilder recibe output_dir = out_dir
    call_kwargs = ctx["MockPkg"].call_args.kwargs
    assert call_kwargs.get("output_dir") == out_dir


# ---------------------------------------------------------------------------
# generate — fallo cuando validación tiene errores (no ZIP)
# ---------------------------------------------------------------------------


def test_generate_exits_1_when_validation_errors() -> None:
    """Si la validación tiene errores, el comando debe salir con código 1 sin ZIP."""
    with _patch_planner(), _patch_pipeline(has_validation_errors=True):
        result = runner.invoke(
            app, ["generate", "--complexity", "BAJA", "--unit", "Test"]
        )
    assert result.exit_code == 1
    assert "Empaquetado omitido" in result.output or "errores" in result.output


def test_generate_exits_1_when_validation_errors_no_zip_message() -> None:
    """Con errores de validación no debe aparecer mensaje de ZIP creado."""
    with _patch_planner(), _patch_pipeline(has_validation_errors=True):
        result = runner.invoke(
            app, ["generate", "--complexity", "BAJA", "--unit", "Test"]
        )
    assert result.exit_code == 1
    assert "Generación completada" not in result.output


def test_generate_package_builder_not_called_when_validation_errors() -> None:
    """PackageBuilder nunca debe llamarse cuando hay errores de validación."""
    with _patch_planner(), _patch_pipeline(has_validation_errors=True) as ctx:
        runner.invoke(app, ["generate", "--complexity", "BAJA", "--unit", "Test"])
    ctx["MockPkg"].return_value.build.assert_not_called()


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
    assert "/v1" not in result.output


def test_providers_does_not_expose_raw_keys() -> None:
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
    assert "generate" in result.output or result.exit_code in (0, 2)
