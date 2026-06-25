"""Interfaz de línea de comandos de Altamira Gen."""

import random
from pathlib import Path

import typer

from altamira_gen.config import get_settings
from altamira_gen.domain.models import ComplexityLevel, GenerationRequest, QuantityAllocation
from altamira_gen.generation.phase5_service import Phase5Error, Phase5Service
from altamira_gen.generation.phase6_service import Phase6Service
from altamira_gen.llm.factory import create_provider, provider_status
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.functional_planner import FunctionalPlanner
from altamira_gen.planning.name_allocator import PhysicalNameAllocator
from altamira_gen.planning.quantity_allocator import QuantityAllocator
from altamira_gen.planning.unit_catalog import FunctionalUnitCatalog
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.repair.coordinator import RepairCoordinator
from altamira_gen.validation.models import ValidationContext
from altamira_gen.validation.suite import ValidationSuite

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
        help="Directorio de salida para el paquete ZIP (Fase 6+). "
        "El workspace se genera siempre en runs/<run_id>/workspace/.",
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
    semantic_fixtures: Path | None = typer.Option(
        None,
        "--semantic-fixtures",
        help=(
            "Directorio con fixtures JSON de modelos semánticos (PGM-NNN.json). "
            "Si se proporciona, se renderiza el workspace completo sin llamar al LLM."
        ),
    ),
) -> None:
    """Genera un paquete sintético Altamira .zip con artefactos coherentes.

    Cuando se proporcionan --blueprint-file y --semantic-fixtures, la generación
    es completamente determinística: no se realizan llamadas a ningún proveedor LLM.
    El workspace queda en runs/<run_id>/workspace/.
    """
    cfg = get_settings()
    effective_seed = seed if seed is not None else random.randint(0, 2**32 - 1)

    typer.echo(
        f"[altamira-gen] Generación iniciada — unidad={unit!r}, "
        f"complejidad={complexity.value}, proveedor={provider}, seed={effective_seed}"
    )
    if module_code is not None:
        typer.echo(f"[altamira-gen] Código de módulo: {module_code}")
    if blueprint_file is not None:
        typer.echo(f"[altamira-gen] Usando blueprint existente: {blueprint_file}")
    if semantic_fixtures is not None:
        typer.echo(f"[altamira-gen] Fixtures semánticos: {semantic_fixtures}")

    request = GenerationRequest(
        complexity=complexity,
        unit=unit,
        provider=provider,
        seed=effective_seed,
        output_dir=str(output),
        module_code=module_code,
    )

    # Asignación determinística de cantidades y nombres
    unit_catalog = FunctionalUnitCatalog()
    resolved_code = unit_catalog.resolve_module_code(unit, module_code)

    profile_repo = ComplexityProfileRepository()
    profile = profile_repo.get(complexity)
    counts, targets = QuantityAllocator(profile, effective_seed).allocate()
    names = PhysicalNameAllocator(resolved_code).allocate(counts)
    allocation = QuantityAllocation(counts=counts, targets=targets, names=names)

    runs_dir = Path(cfg.altamira_gen_runs_dir)

    # El proveedor LLM no se instancia cuando se usa blueprint_file
    llm_provider = None if blueprint_file is not None else create_provider(cfg)
    planner = FunctionalPlanner(llm_provider=llm_provider, runs_dir=runs_dir)

    if blueprint_file is not None:
        blueprint = planner.load_blueprint_from_file(blueprint_file, request, allocation)
    else:
        blueprint = planner.create_blueprint(request, allocation)

    run_id = blueprint.run_id
    typer.echo(f"[altamira-gen] run_id={run_id}")
    typer.echo(f"[altamira-gen] Sistemas: {len(blueprint.systems)}")
    num_progs = blueprint.counts.total_programs if blueprint.counts else 0
    typer.echo(f"[altamira-gen] Programas: {num_progs}")
    typer.echo(f"[altamira-gen] Reglas: {len(blueprint.rules)}")
    typer.echo(f"[altamira-gen] Blueprint en: {runs_dir / run_id / 'blueprint.json'}")

    # Fase 5: render del workspace cuando se proporcionan fixtures semánticos
    if semantic_fixtures is not None:
        run_dir = runs_dir / run_id
        service = Phase5Service(
            blueprint=blueprint,
            run_dir=run_dir,
            fixture_dir=semantic_fixtures,
            seed=effective_seed,
        )
        try:
            result = service.run()
        except Phase5Error as exc:
            typer.echo(f"[altamira-gen] ERROR Fase 5: {exc}", err=True)
            raise typer.Exit(code=1) from exc
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR inesperado en render: {exc}", err=True)
            raise typer.Exit(code=1) from exc

        typer.echo("[altamira-gen] Registry construido")
        typer.echo(f"[altamira-gen] Modelos semánticos cargados: {result.semantic_models_loaded}")
        typer.echo(f"[altamira-gen] Artefactos renderizados: {result.total_artifacts}")
        for art_type, count in sorted(result.artifact_counts.items()):
            typer.echo(f"[altamira-gen]   {art_type}: {count}")
        typer.echo(f"[altamira-gen] Workspace: {result.workspace}")
        typer.echo("[altamira-gen] Generación parcial Fase 5 completada")

        # Fase 6: métricas y expansión
        try:
            registry = ArtifactRegistry(blueprint)
            phase6 = Phase6Service(
                blueprint=blueprint,
                registry=registry,
                workspace=result.workspace,
                profile=profile,
                models=result.built_models,
                seed=effective_seed,
            )
            metrics_result = phase6.run(run_dir)
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR Fase 6: {exc}", err=True)
            raise typer.Exit(code=1) from exc

        total_loc = metrics_result.metrics.total_business_loc
        med_cyc = metrics_result.metrics.median_cyclomatic
        total_coup = metrics_result.metrics.total_coupling
        typer.echo(
            f"[altamira-gen] Métricas: LOC={total_loc}, "
            f"ciclomática-med={med_cyc:.1f}, acoplamiento={total_coup}"
        )
        typer.echo(
            f"[altamira-gen] Expansión: {metrics_result.iterations_run} iteración(es), "
            f"en-rango={metrics_result.all_in_range}"
        )
        typer.echo(f"[altamira-gen] metrics.json: {metrics_result.metrics_path}")

        # Fase 7: validación y reparación
        try:
            repair_coord = RepairCoordinator(
                blueprint=blueprint,
                registry=registry,
                workspace=result.workspace,
                run_dir=run_dir,
                llm=llm_provider,
                metrics_path=metrics_result.metrics_path,
            )
            repair_outcome = repair_coord.run()
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR Fase 7: {exc}", err=True)
            raise typer.Exit(code=1) from exc

        final_report = repair_outcome.final_report
        typer.echo(
            f"[altamira-gen] Validación: {final_report.error_count} errores, "
            f"{final_report.warning_count} warnings, "
            f"ciclos={repair_outcome.cycles_run}"
        )
        if final_report.has_errors:
            typer.echo(
                "[altamira-gen] AVISO: quedan errores de validación sin resolver. "
                "Revisar validation-report.json.",
                err=True,
            )
        else:
            typer.echo("[altamira-gen] Validación superada — sin errores")
        vr_path = run_dir / "validation-report.json"
        typer.echo(f"[altamira-gen] validation-report.json: {vr_path}")

    raise typer.Exit(code=0)


@app.command()
def validate(
    package: Path = typer.Argument(
        ...,
        help="Ruta al workspace o directorio del paquete a validar.",
        exists=True,
    ),
    blueprint_file: Path | None = typer.Option(
        None,
        "--blueprint-file",
        help="Blueprint JSON requerido para validación cruzada.",
    ),
) -> None:
    """Valida la estructura y coherencia de un workspace o directorio Altamira.

    Sale con código 0 si no hay errores, código 1 si hay errores de validación.
    """
    import json as _json

    typer.echo(f"[altamira-gen] Validando: {package}")

    workspace = package if package.is_dir() else package.parent

    # Cargar blueprint si se proporciona
    if blueprint_file is not None:
        try:
            from altamira_gen.domain.blueprint import PackageBlueprint

            bp_data = _json.loads(blueprint_file.read_text(encoding="utf-8"))
            blueprint = PackageBlueprint.model_validate(bp_data)
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR: no se pudo cargar el blueprint: {exc}", err=True)
            raise typer.Exit(code=1) from exc
    else:
        # Buscar blueprint.json junto al workspace
        candidates = [
            workspace.parent / "blueprint.json",
            workspace / "blueprint.json",
        ]
        blueprint_path = next((p for p in candidates if p.is_file()), None)
        if blueprint_path is None:
            typer.echo(
                "[altamira-gen] AVISO: --blueprint-file no proporcionado; "
                "las validaciones cruzadas estarán limitadas.",
                err=True,
            )
            raise typer.Exit(code=0)
        try:
            from altamira_gen.domain.blueprint import PackageBlueprint

            bp_data = _json.loads(blueprint_path.read_text(encoding="utf-8"))
            blueprint = PackageBlueprint.model_validate(bp_data)
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR: blueprint inválido: {exc}", err=True)
            raise typer.Exit(code=1) from exc

    registry = ArtifactRegistry(blueprint)
    run_dir = workspace.parent
    ctx = ValidationContext(
        workspace=workspace,
        run_dir=run_dir,
        blueprint=blueprint,
        registry=registry,
    )

    suite = ValidationSuite()
    report = suite.run(ctx)

    typer.echo(
        f"[altamira-gen] Resultado: {report.error_count} errores, "
        f"{report.warning_count} warnings"
    )
    for issue in report.errors():
        typer.echo(f"  ERROR [{issue.code}] {issue.message}", err=True)
    for issue in report.warnings():
        typer.echo(f"  WARN  [{issue.code}] {issue.message}")

    if report.has_errors:
        raise typer.Exit(code=1)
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
    """Muestra la configuración activa de proveedores LLM sin exponer claves.

    No realiza llamadas reales a ninguna API.
    """
    cfg = get_settings()
    status = provider_status(cfg)

    openai_info = status["openai"]
    pwc_info = status["pwc_gateway"]

    typer.echo("=== Proveedores LLM — estado de configuración ===")
    typer.echo(f"Proveedor activo : {status['active']}")
    typer.echo(f"Timeout          : {status['timeout_seconds']}s")
    typer.echo(f"Reintentos máx.  : {status['max_retries']}")

    typer.echo("")
    typer.echo("[OpenAI]")
    assert isinstance(openai_info, dict)
    _ready_label = "lista" if openai_info["ready"] else "INCOMPLETA"
    typer.echo(f"  Configuración  : {_ready_label}")
    typer.echo(f"  Modelo         : {openai_info['model']}")
    _show_key_status("  API Key       ", bool(openai_info["key_configured"]))

    typer.echo("")
    typer.echo("[PwC GenAI Gateway]")
    assert isinstance(pwc_info, dict)
    _pwc_ready_label = "lista" if pwc_info["ready"] else "INCOMPLETA"
    typer.echo(f"  Configuración  : {_pwc_ready_label}")
    typer.echo(f"  Modelo         : {pwc_info['model']}")
    typer.echo(f"  Base URL       : {pwc_info['base_url_sanitized']}")
    _show_key_status("  API Key       ", bool(pwc_info["key_configured"]))


def _show_key_status(label: str, configured: bool) -> None:
    """Muestra si una clave está configurada sin revelar su valor."""
    if configured:
        typer.echo(f"{label}: ******** (configurada)")
    else:
        typer.echo(f"{label}: (no configurada)")
