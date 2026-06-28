"""Comandos CLI de altamira-gen — generador sintético de paquetes Altamira.

Desarrollado por el equipo AI Factory Argentina de PwC.

Expone cinco comandos operativos: generate, validate, inspect, providers y smoke-test.
La lógica de negocio reside en los servicios especializados (planning, generation,
validation, packaging); esta capa CLI solo orquesta la secuencia de alto nivel y
gestiona la salida al usuario.

Notas de diseño:
- La pipeline (Fases 5-8) siempre se ejecuta después del blueprint, independientemente
  de si se proporcionan --semantic-fixtures. Si se proveen, el render usa los fixtures
  en lugar de llamar al LLM semántico; si no, usa generación determinística.
- El comando `generate` termina con exit code 1 cuando no crea un ZIP. Un exit 0 sin ZIP
  sería una terminación silenciosa que enmascara errores de validación.
- El proveedor LLM no se instancia cuando se usa --blueprint-file; en ese caso el
  dimensionamiento y los nombres ya están fijados en el blueprint del disco.
"""

import json
import random
from datetime import UTC
from pathlib import Path

import typer

from altamira_gen.config import get_settings
from altamira_gen.domain.models import ComplexityLevel, GenerationRequest, QuantityAllocation
from altamira_gen.generation.phase5_service import Phase5Error, Phase5Service
from altamira_gen.generation.phase6_service import Phase6Service
from altamira_gen.llm.factory import create_provider, provider_status
from altamira_gen.packaging.package_builder import PackageBuilder, PackageBuildError
from altamira_gen.packaging.zip_inspector import inspect_zip, validate_zip_profile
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
        help=(
            "Directorio base de salida. "
            "El ZIP se guarda en output/packages/; "
            "el workspace en output/workspace/<run_id>/."
        ),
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
    El workspace queda en output/workspace/<run_id>/ y el ZIP en output/packages/.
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
    typer.echo(f"[altamira-gen] Blueprint preparado — run_id={run_id}")
    typer.echo(f"[altamira-gen] Sistemas: {len(blueprint.systems)}")
    num_progs = blueprint.counts.total_programs if blueprint.counts else 0
    typer.echo(f"[altamira-gen] Programas: {num_progs}")
    typer.echo(f"[altamira-gen] Reglas: {len(blueprint.rules)}")

    # Fase 5: render del workspace
    run_dir = runs_dir / run_id
    workspace_dir = output / "workspace" / run_id

    service = Phase5Service(
        blueprint=blueprint,
        run_dir=run_dir,
        fixture_dir=semantic_fixtures,
        seed=effective_seed,
        workspace_dir=workspace_dir,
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
    typer.echo(
        f"[altamira-gen] Modelos semánticos preparados "
        f"({result.semantic_models_loaded} programas)"
    )
    typer.echo(
        f"[altamira-gen] Artefactos renderizados ({result.total_artifacts} total)"
    )
    for art_type, count in sorted(result.artifact_counts.items()):
        typer.echo(f"[altamira-gen]   {art_type}: {count}")
    typer.echo(f"[altamira-gen] Workspace: {result.workspace}")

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

    # Métricas iniciales
    im = metrics_result.initial_metrics
    typer.echo(
        f"[altamira-gen] Métricas iniciales: "
        f"LOC={im.total_business_loc}, "
        f"ciclomática-mediana={im.median_cyclomatic:.1f}, "
        f"acoplamiento={im.total_coupling}, "
        f"clasificación={im.package_classification.value}"
    )
    typer.echo(
        f"[altamira-gen] Expansión: {metrics_result.iterations_run} iteración(es)"
    )

    # Métricas finales
    fm = metrics_result.metrics
    classification_matches = blueprint.complexity == fm.package_classification
    coincide_str = "sí" if classification_matches else "no"
    typer.echo(
        f"[altamira-gen] Métricas finales: "
        f"LOC={fm.total_business_loc}, "
        f"ciclomática-mediana={fm.median_cyclomatic:.1f}, "
        f"acoplamiento={fm.total_coupling}"
    )
    typer.echo(
        f"[altamira-gen]   clasificación calculada={fm.package_classification.value}, "
        f"solicitada={blueprint.complexity.value}, "
        f"coincide={coincide_str}"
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
    if final_report.has_errors:
        typer.echo(
            f"[altamira-gen] Validación: {final_report.error_count} errores, "
            f"{final_report.warning_count} warnings — hay errores sin resolver",
            err=True,
        )
    else:
        typer.echo(
            f"[altamira-gen] Validación: OK "
            f"({final_report.error_count} errores, "
            f"{final_report.warning_count} warnings, "
            f"ciclos={repair_outcome.cycles_run})"
        )

    # Fase 8: empaquetado ZIP — omitido si hay errores sin resolver
    if final_report.has_errors:
        typer.echo(
            "[altamira-gen] Empaquetado omitido — hay errores de validación.",
            err=True,
        )
        raise typer.Exit(code=1)

    try:
        builder = PackageBuilder(
            blueprint=blueprint,
            registry=registry,
            workspace=result.workspace,
            run_dir=run_dir,
            metrics=metrics_result.metrics,
            validation_report=final_report,
            output_dir=output,
            seed=effective_seed,
        )
        pkg_result = builder.build()
    except PackageBuildError as exc:
        typer.echo(f"[altamira-gen] ERROR Fase 8: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    except Exception as exc:
        typer.echo(f"[altamira-gen] ERROR inesperado en empaquetado: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"[altamira-gen] ZIP: {pkg_result.zip_path}")
    typer.echo(f"[altamira-gen] SHA-256: {pkg_result.zip_sha256}")
    typer.echo("[altamira-gen] Generación completada")
    typer.echo(f"[altamira-gen] result.json: {pkg_result.result_path}")
    raise typer.Exit(code=0)


@app.command()
def validate(
    package: Path = typer.Argument(
        ...,
        help="Ruta al workspace, directorio o archivo .zip a validar.",
        exists=True,
    ),
    blueprint_file: Path | None = typer.Option(
        None,
        "--blueprint-file",
        help="Blueprint JSON requerido para validación cruzada.",
    ),
) -> None:
    """Valida la estructura y coherencia de un workspace o archivo ZIP Altamira.

    Sale con código 0 si no hay errores, código 1 si hay errores de validación.
    """
    typer.echo(f"[altamira-gen] Validando: {package}")

    # Rama ZIP
    if package.suffix.lower() == ".zip":
        result = inspect_zip(package)
        is_structural_valid = result.is_valid

        typer.echo(
            f"[altamira-gen] STRUCTURAL_VALID: {'true' if is_structural_valid else 'false'}"
        )
        typer.echo(
            f"[altamira-gen] manifest.xml: {'OK' if result.manifest_present else 'FALTA'}, "
            f"XML válido: {'sí' if result.manifest_valid_xml else 'no'}"
        )
        typer.echo(
            f"[altamira-gen] Archivos en ZIP: {len(result.entries)}, "
            f"total sin comprimir: {result.total_uncompressed} bytes"
        )
        for meta_key, meta_val in result.manifest_metadata.items():
            typer.echo(f"  {meta_key}: {meta_val}")
        for zip_issue in result.issues:
            typer.echo(f"  ISSUE: {zip_issue}", err=True)

        # PROFILE_VALID — solo se evalúa cuando la estructura es correcta
        if is_structural_valid:
            profile_valid, profile_reasons = validate_zip_profile(package)
        else:
            profile_valid = False
            profile_reasons = ["STRUCTURAL_VALID=false — validación de perfil omitida"]

        typer.echo(
            f"[altamira-gen] PROFILE_VALID:    {'true' if profile_valid else 'false'}"
        )
        for reason in profile_reasons:
            if not profile_valid:
                typer.echo(f"  {reason}", err=True)
            else:
                typer.echo(f"  {reason}")

        if is_structural_valid and profile_valid:
            typer.echo("[altamira-gen] ZIP válido — estructura y perfil correctos")
            raise typer.Exit(code=0)
        elif not is_structural_valid:
            typer.echo("[altamira-gen] ZIP con problemas estructurales", err=True)
            raise typer.Exit(code=1)
        else:
            typer.echo(
                "[altamira-gen] ZIP estructuralmente válido pero métricas fuera de perfil",
                err=True,
            )
            raise typer.Exit(code=1)

    # Rama workspace
    workspace = package if package.is_dir() else package.parent

    if blueprint_file is not None:
        try:
            from altamira_gen.domain.blueprint import PackageBlueprint

            bp_data = json.loads(blueprint_file.read_text(encoding="utf-8"))
            blueprint = PackageBlueprint.model_validate(bp_data)
        except Exception as exc:
            typer.echo(f"[altamira-gen] ERROR: no se pudo cargar el blueprint: {exc}", err=True)
            raise typer.Exit(code=1) from exc
    else:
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

            bp_data = json.loads(blueprint_path.read_text(encoding="utf-8"))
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
        help="Ruta al archivo .zip del paquete a inspeccionar.",
        exists=True,
    ),
) -> None:
    """Muestra un resumen del contenido de un paquete Altamira sin extraerlo."""
    typer.echo(f"[altamira-gen] Inspeccionando: {package}")

    result = inspect_zip(package)

    if not result.manifest_present:
        typer.echo("[altamira-gen] ERROR: manifest.xml no encontrado en el ZIP.", err=True)
        raise typer.Exit(code=1)

    typer.echo("=== Metadatos del paquete ===")
    for key, val in result.manifest_metadata.items():
        typer.echo(f"  {key:<25}: {val}")

    typer.echo(f"\n=== Contenido ({len(result.entries)} archivos) ===")
    for entry in result.entries:
        typer.echo(f"  {entry.arc_name:<55} {entry.size:>8} bytes")

    typer.echo(
        f"\nTotal sin comprimir : {result.total_uncompressed:,} bytes"
    )
    typer.echo(
        f"Total comprimido    : {result.total_compressed:,} bytes"
    )
    if result.issues:
        typer.echo("\nProblemas detectados:")
        for issue in result.issues:
            typer.echo(f"  - {issue}", err=True)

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


@app.command(name="smoke-test")
def smoke_test(
    profiles: str = typer.Option(
        "BAJA,MEDIA,ALTA,MUY_ALTA",
        "--profiles",
        help="Perfiles a probar, separados por coma. Ej: BAJA,MEDIA",
    ),
    seed: int = typer.Option(
        42,
        "--seed",
        help="Semilla para reproducibilidad de los smoke tests.",
    ),
    output: Path = typer.Option(
        Path("./output"),
        "--output",
        "-o",
        help="Directorio de salida para los ZIPs generados.",
    ),
    report_dir: Path = typer.Option(
        Path("./runs/smoke-tests"),
        "--report-dir",
        help="Directorio base donde se escribe el reporte consolidado.",
    ),
) -> None:
    """Ejecuta smoke tests para los perfiles solicitados sin llamadas LLM reales.

    BAJA/MEDIA: pipeline completa (Fases 5-8), verifica ZIP y SHA-256.
    ALTA/MUY_ALTA: pipeline reducida (Fases 5-6), verifica métricas por programa.

    El reporte se escribe en --report-dir/<timestamp>/report.json.
    """
    from datetime import datetime

    from altamira_gen.smoke.report import write_report
    from altamira_gen.smoke.runner import SmokeTestRunner

    profile_list = [p.strip().upper() for p in profiles.split(",") if p.strip()]
    if not profile_list:
        typer.echo("[smoke-test] ERROR: --profiles no puede estar vacío", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"[smoke-test] Perfiles: {', '.join(profile_list)} | seed={seed}")

    timestamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%S")
    effective_report_dir = report_dir / timestamp

    runner = SmokeTestRunner(
        seed=seed,
        output_dir=output,
        runs_dir=Path("./runs"),
    )
    results = runner.run(profile_list)

    # Mostrar resultados por perfil
    from altamira_gen.smoke.runner import STATUS_PASS, STATUS_REDUCED_ONLY

    for r in results:
        if r.status == STATUS_PASS:
            icon = "OK"
        elif r.status == STATUS_REDUCED_ONLY:
            icon = "REDUCED_ONLY"
        else:
            icon = r.status
        typer.echo(
            f"[smoke-test] [{icon}] {r.profile} — "
            f"{r.total_programs} programas, "
            f"{r.duration_seconds:.1f}s"
            + (" (escala reducida)" if r.reduced_scale else "")
        )
        if r.zip_path:
            typer.echo(f"  ZIP   : {r.zip_path}")
        if r.sha256:
            typer.echo(f"  SHA256: {r.sha256}")
        for pm in r.per_program_metrics:
            loc_tag = "OK" if pm.loc_in_range else "FUERA"
            cyc_tag = "OK" if pm.cyclomatic_in_range else "FUERA"
            typer.echo(
                f"  {pm.physical_name}: LOC={pm.loc}[{loc_tag}] "
                f"cyc={pm.cyclomatic}[{cyc_tag}] coup={pm.coupling}"
            )
        for reason in r.fail_reasons[:3]:
            typer.echo(f"  MOTIVO: {reason}")
        for msg in r.error_messages:
            typer.echo(f"  ERROR: {msg}", err=True)

    report_path = write_report(results, effective_report_dir)
    typer.echo(f"[smoke-test] Reporte: {report_path}")

    # overall_pass: todos los full-scale son PASS y hay al menos uno
    full_scale = [r for r in results if not r.reduced_scale]
    overall_pass = len(full_scale) > 0 and all(r.status == STATUS_PASS for r in full_scale)
    if overall_pass:
        typer.echo("[smoke-test] RESULTADO GLOBAL: PASS")
        raise typer.Exit(code=0)
    else:
        typer.echo("[smoke-test] RESULTADO GLOBAL: FAIL", err=True)
        raise typer.Exit(code=1)


def _show_key_status(label: str, configured: bool) -> None:
    """Muestra si una clave está configurada sin revelar su valor."""
    if configured:
        typer.echo(f"{label}: ******** (configurada)")
    else:
        typer.echo(f"{label}: (no configurada)")
