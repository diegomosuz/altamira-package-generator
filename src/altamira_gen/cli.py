"""Interfaz de línea de comandos de Altamira Gen."""

from pathlib import Path

import typer

from altamira_gen.config import get_settings
from altamira_gen.domain.models import ComplexityLevel

app = typer.Typer(
    name="altamira-gen",
    help="Generador sintético de paquetes Altamira para core bancario IBM z/OS.",
    no_args_is_help=True,
    add_completion=False,
)


@app.command()
def generate(
    complexity: ComplexityLevel = typer.Option(
        ...,
        "--complexity",
        "-c",
        help="Nivel de complejidad: BAJA, MEDIA, ALTA o MUY_ALTA.",
        case_sensitive=False,
    ),
    unit: str = typer.Option(
        ...,
        "--unit",
        "-u",
        help="Nombre de la unidad funcional bancaria (ej. 'Préstamos').",
    ),
    provider: str = typer.Option(
        "openai",
        "--provider",
        help="Proveedor LLM: openai o pwc_gateway.",
    ),
    seed: int | None = typer.Option(
        None,
        "--seed",
        help="Semilla para reproducibilidad determinística.",
    ),
    output: Path = typer.Option(
        Path("./output"),
        "--output",
        "-o",
        help="Directorio de salida para el paquete ZIP.",
    ),
    module_code: str | None = typer.Option(
        None,
        "--module-code",
        help="Código de módulo de 3 caracteres (A-Z0-9). Se deriva si no se provee.",
    ),
    blueprint_file: Path | None = typer.Option(
        None,
        "--blueprint-file",
        help="Ruta a un blueprint JSON existente para omitir la fase de planning LLM.",
    ),
) -> None:
    """Genera un paquete sintético Altamira .zip con artefactos coherentes."""
    typer.echo(
        f"[altamira-gen] Generación iniciada — unidad={unit!r}, "
        f"complejidad={complexity.value}, proveedor={provider}, seed={seed}"
    )
    if module_code is not None:
        typer.echo(f"[altamira-gen] Código de módulo: {module_code}")
    if blueprint_file is not None:
        typer.echo(f"[altamira-gen] Usando blueprint existente: {blueprint_file}")
    typer.echo(
        "[altamira-gen] Generación no implementada aún. "
        "Fase 1 completada — esqueleto del proyecto."
    )
    raise typer.Exit(code=0)


@app.command()
def validate(
    package: Path = typer.Argument(
        ...,
        help="Ruta al archivo .zip o directorio del paquete a validar.",
        exists=True,
    ),
) -> None:
    """Valida la estructura y coherencia de un paquete Altamira .zip o directorio."""
    typer.echo(f"[altamira-gen] Validando: {package}")
    typer.echo(
        "[altamira-gen] Validación no implementada aún. "
        "Fase 1 completada — esqueleto del proyecto."
    )
    raise typer.Exit(code=0)


@app.command()
def inspect(
    package: Path = typer.Argument(
        ...,
        help="Ruta al archivo .zip o directorio del paquete a inspeccionar.",
        exists=True,
    ),
) -> None:
    """Muestra un resumen del contenido de un paquete Altamira sin extraerlo."""
    typer.echo(f"[altamira-gen] Inspeccionando: {package}")
    typer.echo(
        "[altamira-gen] Inspección no implementada aún. "
        "Fase 1 completada — esqueleto del proyecto."
    )
    raise typer.Exit(code=0)


@app.command()
def providers() -> None:
    """Muestra la configuración activa de proveedores LLM sin exponer claves."""
    cfg = get_settings()

    typer.echo("=== Proveedores LLM configurados ===")
    typer.echo(f"Proveedor activo : {cfg.llm_provider.value}")
    typer.echo(f"Timeout          : {cfg.llm_timeout_seconds}s")
    typer.echo(f"Reintentos máx.  : {cfg.llm_max_retries}")
    typer.echo("")
    typer.echo("[OpenAI]")
    typer.echo(f"  Modelo   : {cfg.openai_model}")
    _show_key_status("  API Key  ", cfg.openai_api_key)
    typer.echo("")
    typer.echo("[PwC GenAI Gateway]")
    typer.echo(f"  Modelo   : {cfg.pwc_genai_model}")
    typer.echo(f"  Base URL : {cfg.pwc_genai_base_url or '(no configurada)'}")
    _show_key_status("  API Key  ", cfg.pwc_genai_api_key)


def _show_key_status(label: str, key: str) -> None:
    """Muestra si una clave está configurada sin revelar su valor."""
    if key:
        typer.echo(f"{label}: {'*' * 8} (configurada)")
    else:
        typer.echo(f"{label}: (no configurada)")
