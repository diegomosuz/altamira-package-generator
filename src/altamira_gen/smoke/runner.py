"""SmokeTestRunner: pipeline fixture-based para los cuatro perfiles de complejidad.

Desarrollado por el equipo AI Factory Argentina de PwC.

Estados de resultado:
  PASS         — pipeline completa, todas las condiciones de perfil cumplidas.
  FAIL         — pipeline completa, al menos una condición incumplida.
  REDUCED_ONLY — prueba técnica reducida (Fases 5-6 sin packaging); no certifica el perfil.
  SKIPPED      — no ejecutada.
  ERROR        — fallo técnico inesperado.

``REDUCED_ONLY`` nunca incrementa ``profiles_passed`` en el reporte consolidado.
``overall_status=PASS`` solo cuando todos los perfiles full-scale tienen ``status=PASS``.

El smoke-test usa ``FakeLLMProvider`` implícitamente (Phase5Service con fixture_dir o con
generación determinística). Esto permite:
- Validar la matriz oficial de complejidad sin costo de API.
- Detectar regresiones en la pipeline determinística (render, métricas, validación, ZIP).
- Ser reproducible: mismo seed → mismo resultado, siempre.

No certifica la calidad semántica de un LLM real. Para eso, usar ``altamira-gen generate``
con ``--provider openai`` y verificar manualmente ``STRUCTURAL_VALID`` y ``PROFILE_VALID``.
"""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from altamira_gen._paths import find_fixtures_dir
from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ComplexityLevel, ComplexityProfile
from altamira_gen.generation.phase5_service import Phase5Service
from altamira_gen.generation.phase6_service import Phase6Service
from altamira_gen.metrics.classifier import _LEVEL_ORDER, classify_by_cyclomatic
from altamira_gen.metrics.models import MetricStatus, PackageMetrics
from altamira_gen.packaging.package_builder import PackageBuilder, PackageBuildError
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.suite import ValidationSuite

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes de estado
# ---------------------------------------------------------------------------

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_REDUCED_ONLY = "REDUCED_ONLY"
STATUS_SKIPPED = "SKIPPED"
STATUS_ERROR = "ERROR"


# ---------------------------------------------------------------------------
# Modelos de resultado
# ---------------------------------------------------------------------------


@dataclass
class SmokeProgramMetrics:
    physical_name: str
    loc: int
    cyclomatic: float
    coupling: int
    loc_in_range: bool
    cyclomatic_in_range: bool


@dataclass
class SmokeTestResult:
    profile: str
    unit: str
    seed: int
    status: str  # PASS | FAIL | REDUCED_ONLY | SKIPPED | ERROR
    reduced_scale: bool

    # Cantidades
    total_systems: int = 0
    total_programs: int = 0
    total_copybooks: int = 0
    total_jcl: int = 0
    total_procs: int = 0
    total_tables: int = 0
    total_rules: int = 0

    # Métricas
    total_loc: int = 0
    median_cyclomatic: float = 0.0
    total_coupling: int = 0
    package_score: float = 0.0
    calculated_complexity: str = ""
    requested_complexity: str = ""
    coincide: bool = False

    # Banderas de cumplimiento
    program_target_loc_met: bool = False
    package_loc_range_met: bool = False
    system_cyclomatic_range_met: bool = False
    system_coupling_range_met: bool = False
    quantity_matrix_met: bool = False
    package_generated: bool = False
    package_validated: bool = False

    # Validación
    validation_errors: int = 0
    validation_warnings: int = 0

    # Paquete
    zip_path: str | None = None
    zip_size_bytes: int | None = None
    sha256: str | None = None

    # Detalle por programa
    per_program_metrics: list[SmokeProgramMetrics] = field(default_factory=list)

    # Razones de fallo
    fail_reasons: list[str] = field(default_factory=list)
    error_messages: list[str] = field(default_factory=list)

    duration_seconds: float = 0.0

    def as_dict(self) -> dict:  # type: ignore[return]
        return {
            "profile": self.profile,
            "unit": self.unit,
            "seed": self.seed,
            "status": self.status,
            "reduced_scale": self.reduced_scale,
            "total_systems": self.total_systems,
            "total_programs": self.total_programs,
            "total_copybooks": self.total_copybooks,
            "total_jcl": self.total_jcl,
            "total_procs": self.total_procs,
            "total_tables": self.total_tables,
            "total_rules": self.total_rules,
            "total_loc": self.total_loc,
            "median_cyclomatic": self.median_cyclomatic,
            "total_coupling": self.total_coupling,
            "package_score": self.package_score,
            "calculated_complexity": self.calculated_complexity,
            "requested_complexity": self.requested_complexity,
            "coincide": self.coincide,
            "program_target_loc_met": self.program_target_loc_met,
            "package_loc_range_met": self.package_loc_range_met,
            "system_cyclomatic_range_met": self.system_cyclomatic_range_met,
            "system_coupling_range_met": self.system_coupling_range_met,
            "quantity_matrix_met": self.quantity_matrix_met,
            "package_generated": self.package_generated,
            "package_validated": self.package_validated,
            "validation_errors": self.validation_errors,
            "validation_warnings": self.validation_warnings,
            "zip_path": self.zip_path,
            "zip_size_bytes": self.zip_size_bytes,
            "sha256": self.sha256,
            "per_program_metrics": [
                {
                    "physical_name": p.physical_name,
                    "loc": p.loc,
                    "cyclomatic": p.cyclomatic,
                    "coupling": p.coupling,
                    "loc_in_range": p.loc_in_range,
                    "cyclomatic_in_range": p.cyclomatic_in_range,
                }
                for p in self.per_program_metrics
            ],
            "fail_reasons": self.fail_reasons,
            "error_messages": self.error_messages,
            "duration_seconds": round(self.duration_seconds, 2),
        }


# ---------------------------------------------------------------------------
# Verificador de cumplimiento
# ---------------------------------------------------------------------------


def _check_compliance(
    profile: ComplexityProfile,
    fm: PackageMetrics,
    bp: PackageBlueprint,
    validation_errors: int,
    zip_path: str | None,
    sha256: str | None,
    per_program: list[SmokeProgramMetrics],
) -> tuple[dict[str, bool], list[str]]:
    """Verifica el cumplimiento de las condiciones de PASS.

    Retorna (flags_dict, fail_reasons).
    Nunca fabrica métricas: solo lee fm (PackageMetrics) y bp (PackageBlueprint).
    coincide es la conjunción de TODOS los demás flags.
    """
    fail: list[str] = []
    requested = fm.complexity_requested

    # 1. LOC por programa en rango del perfil
    program_target_loc_met = all(p.loc_in_range for p in per_program)
    if not program_target_loc_met:
        bad = [p for p in per_program if not p.loc_in_range]
        fail.append(
            f"program_target_loc_met=False: {len(bad)} programa(s) fuera del rango "
            f"LOC [{profile.loc_per_program.min},{profile.loc_per_program.max}]: "
            + ", ".join(f"{p.physical_name}={p.loc}" for p in bad)
        )

    # 2. LOC total del paquete en rango loc_system
    package_loc_range_met = profile.loc_system.contains(fm.total_business_loc)
    if not package_loc_range_met:
        fail.append(
            f"package_loc_range_met=False: LOC total={fm.total_business_loc} "
            f"fuera de [{profile.loc_system.min},{profile.loc_system.max}]"
        )

    # 3. Ciclomática: la mediana del paquete debe clasificar >= nivel solicitado.
    #    Bandas (YAML cyclomatic_system_max): BAJA≤26, MEDIA 27-32, ALTA 33-41, MUY_ALTA≥42.
    median_cyc = int(fm.median_cyclomatic)
    cyc_level = classify_by_cyclomatic(median_cyc)
    system_cyclomatic_range_met = _LEVEL_ORDER[cyc_level] >= _LEVEL_ORDER[requested]
    if not system_cyclomatic_range_met:
        # Derivar umbral del perfil solicitado desde cyclomatic_system_max
        fail.append(
            f"system_cyclomatic_range_met=False: mediana ciclomatica={fm.median_cyclomatic} "
            f"clasifica como {cyc_level} (requerido >={requested}); "
            f"se necesita mediana >{profile.cyclomatic_system_max - 1} para {requested.value} "
            f"(cyclomatic_system_max del nivel anterior)"
        )

    # 4. Acoplamiento por sistema: suma de coupling de todos los programas del sistema
    #    debe estar en coupling_component del perfil.
    sys_coupling_ok = True
    for sys_m in fm.systems:
        sys_total = sum(pm.coupling for pm in sys_m.programs)
        if not profile.coupling_component.contains(sys_total):
            sys_coupling_ok = False
            fail.append(
                f"system_coupling_range_met=False: sistema {sys_m.system_id} "
                f"acoplamiento total={sys_total} fuera de "
                f"[{profile.coupling_component.min},{profile.coupling_component.max}]"
            )
    system_coupling_range_met = sys_coupling_ok

    # 5. Matriz de cantidades — totales del paquete
    if bp.counts is None:
        fail.append("quantity_matrix_met=False: blueprint.counts es None")
        flags = {
            "program_target_loc_met": program_target_loc_met,
            "package_loc_range_met": package_loc_range_met,
            "system_cyclomatic_range_met": system_cyclomatic_range_met,
            "system_coupling_range_met": system_coupling_range_met,
            "quantity_matrix_met": False,
            "package_generated": False,
            "package_validated": False,
        }
        flags["coincide"] = False
        return flags, fail

    counts = bp.counts
    qty_ok = True

    if not profile.systems.contains(counts.num_systems):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: sistemas={counts.num_systems} "
            f"fuera de [{profile.systems.min},{profile.systems.max}]"
        )

    total_programs = counts.total_programs
    if not profile.programs_total.contains(total_programs):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: total_programas={total_programs} "
            f"fuera de [{profile.programs_total.min},{profile.programs_total.max}]"
        )

    total_copybooks = counts.total_copybooks
    if not profile.copybooks_total.contains(total_copybooks):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: total_copybooks={total_copybooks} "
            f"fuera de [{profile.copybooks_total.min},{profile.copybooks_total.max}]"
        )

    if not profile.tables.contains(counts.num_tables):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: tablas={counts.num_tables} "
            f"fuera de [{profile.tables.min},{profile.tables.max}]"
        )
    if not profile.jobs.contains(counts.num_jobs):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: jobs={counts.num_jobs} "
            f"fuera de [{profile.jobs.min},{profile.jobs.max}]"
        )
    if not profile.procs.contains(counts.num_procs):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: procs={counts.num_procs} "
            f"fuera de [{profile.procs.min},{profile.procs.max}]"
        )
    if not profile.rules.contains(counts.num_rules):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: reglas={counts.num_rules} "
            f"fuera de [{profile.rules.min},{profile.rules.max}]"
        )
    quantity_matrix_met = qty_ok

    # 6. ZIP y SHA-256 existen
    package_generated = zip_path is not None and sha256 is not None
    if not package_generated:
        fail.append("package_generated=False: ZIP o SHA-256 ausente")

    # 7. Validación sin errores
    package_validated = package_generated and validation_errors == 0
    if not package_validated:
        if package_generated and validation_errors > 0:
            fail.append(f"package_validated=False: {validation_errors} error(es) de validacion")

    # 8. Complejidad calculada coincide con la solicitada
    classification_match = fm.package_classification == requested
    if not classification_match:
        fail.append(
            f"clasificacion calculada={fm.package_classification} "
            f"!= solicitada={requested}"
        )

    flags = {
        "program_target_loc_met": program_target_loc_met,
        "package_loc_range_met": package_loc_range_met,
        "system_cyclomatic_range_met": system_cyclomatic_range_met,
        "system_coupling_range_met": system_coupling_range_met,
        "quantity_matrix_met": quantity_matrix_met,
        "package_generated": package_generated,
        "package_validated": package_validated,
    }

    # coincide = conjunción de TODOS los flags + classification_match
    # Si coincide=True y no hay razones de fallo → PASS
    flags["coincide"] = (
        all(flags.values())
        and classification_match
        and validation_errors == 0
    )
    if not flags["coincide"] and classification_match and all(
        flags[k] for k in flags if k != "coincide"
    ) and validation_errors == 0:
        pass  # coincide ya es False por otro flag
    elif not flags["coincide"] and not classification_match:
        pass  # ya se registró arriba

    return flags, fail


def _determine_full_status(flags: dict[str, bool], fail_reasons: list[str]) -> str:
    """PASS solo si todas las condiciones se cumplen. Nunca para reduced_scale."""
    return STATUS_PASS if all(flags.values()) and not fail_reasons else STATUS_FAIL


# ---------------------------------------------------------------------------
# Runner principal
# ---------------------------------------------------------------------------


class SmokeTestRunner:
    """Ejecuta smoke tests fixture-based para los cuatro perfiles de complejidad.

    Cada perfil se ejecuta en un directorio temporal aislado que se elimina al terminar,
    para evitar interferencias entre perfiles y no acumular workspace intermedios.
    El directorio de salida de ZIPs sí se preserva (``output_dir``).
    """

    def __init__(
        self,
        seed: int = 42,
        output_dir: Path = Path("./output"),
        runs_dir: Path = Path("./runs"),
        fixtures_dir: Path | None = None,
    ) -> None:
        self._seed = seed
        self._output_dir = output_dir
        self._runs_dir = runs_dir
        fx = find_fixtures_dir(fixtures_dir)
        self._baja_bp = fx / "blueprints" / "prestamos_baja.json"
        self._baja_sem = fx / "semantic" / "prestamos_baja"
        self._media_bp = fx / "blueprints" / "cuentas_media.json"
        self._media_sem = fx / "semantic" / "cuentas_media"
        self._alta_bp = fx / "blueprints" / "tarjetas_alta_full.json"
        self._muy_alta_bp = fx / "blueprints" / "pagos_muy_alta_full.json"

    def run(self, profiles: list[str]) -> list[SmokeTestResult]:
        # Directorio de salida aislado por ejecución de smoke test
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        smoke_out = self._runs_dir / "smoke-tests" / ts / "output"
        smoke_out.mkdir(parents=True, exist_ok=True)
        self._current_smoke_out = smoke_out

        results = []
        for profile in profiles:
            runner = getattr(self, f"_run_{profile.lower()}", None)
            if runner is None:
                results.append(
                    SmokeTestResult(
                        profile=profile,
                        unit="?",
                        seed=self._seed,
                        status=STATUS_ERROR,
                        reduced_scale=False,
                        error_messages=[f"Perfil desconocido: {profile!r}"],
                    )
                )
                continue
            try:
                result = runner()
            except Exception as exc:
                log.exception("Smoke test %s falló con excepción inesperada", profile)
                result = SmokeTestResult(
                    profile=profile,
                    unit="?",
                    seed=self._seed,
                    status=STATUS_ERROR,
                    reduced_scale=False,
                    error_messages=[str(exc)],
                )
            results.append(result)
        return results

    # ------------------------------------------------------------------
    # Pipeline completa (todos los perfiles)
    # ------------------------------------------------------------------

    def _run_baja(self) -> SmokeTestResult:
        return self._run_full(
            profile=ComplexityLevel.BAJA,
            unit="Préstamos",
            blueprint_path=self._baja_bp,
            semantic_fixtures=self._baja_sem,
        )

    def _run_media(self) -> SmokeTestResult:
        return self._run_full(
            profile=ComplexityLevel.MEDIA,
            unit="Cuentas",
            blueprint_path=self._media_bp,
            semantic_fixtures=self._media_sem,
        )

    def _run_alta(self) -> SmokeTestResult:
        return self._run_full(
            profile=ComplexityLevel.ALTA,
            unit="Tarjetas de Crédito",
            blueprint_path=self._alta_bp,
            semantic_fixtures=None,
        )

    def _run_muy_alta(self) -> SmokeTestResult:
        return self._run_full(
            profile=ComplexityLevel.MUY_ALTA,
            unit="Pagos",
            blueprint_path=self._muy_alta_bp,
            semantic_fixtures=None,
        )

    def _run_full(
        self,
        profile: ComplexityLevel,
        unit: str,
        blueprint_path: Path,
        semantic_fixtures: Path | None,
    ) -> SmokeTestResult:
        t0 = time.monotonic()
        tmpdir = Path(tempfile.mkdtemp(prefix="alt_smoke_"))
        try:
            return self._execute_full(
                profile=profile,
                unit=unit,
                blueprint_path=blueprint_path,
                semantic_fixtures=semantic_fixtures,
                tmpdir=tmpdir,
            )
        except Exception as exc:
            log.exception("Pipeline completa %s falló", profile.value)
            return SmokeTestResult(
                profile=profile.value,
                unit=unit,
                seed=self._seed,
                status=STATUS_ERROR,
                reduced_scale=False,
                error_messages=[str(exc)],
                duration_seconds=time.monotonic() - t0,
            )
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _execute_full(
        self,
        profile: ComplexityLevel,
        unit: str,
        blueprint_path: Path,
        semantic_fixtures: Path | None,
        tmpdir: Path,
    ) -> SmokeTestResult:
        t0 = time.monotonic()
        run_dir = tmpdir / "run"
        workspace = tmpdir / "workspace"
        run_dir.mkdir(parents=True)

        bp = self._load_blueprint(blueprint_path)
        registry = ArtifactRegistry(bp)
        profile_obj = ComplexityProfileRepository().get(profile)

        # Fase 5 — fixture_dir=None usa generación determinística para todos los programas
        svc5 = Phase5Service(
            blueprint=bp,
            run_dir=run_dir,
            fixture_dir=semantic_fixtures,
            seed=self._seed,
            workspace_dir=workspace,
        )
        result5 = svc5.run()

        # Fase 6
        svc6 = Phase6Service(
            blueprint=bp,
            registry=registry,
            workspace=result5.workspace,
            profile=profile_obj,
            models=result5.built_models,
            seed=self._seed,
        )
        metrics_result = svc6.run(run_dir)
        fm = metrics_result.metrics

        per_program = self._extract_per_program(fm, profile_obj)

        # Fase 7
        from altamira_gen.validation.models import ValidationContext

        ctx = ValidationContext(
            workspace=result5.workspace,
            run_dir=run_dir,
            blueprint=bp,
            registry=registry,
            metrics_path=metrics_result.metrics_path,
        )
        report = ValidationSuite().run(ctx)
        val_errors = sum(1 for i in report.issues if i.severity.value == "ERROR")
        val_warnings = sum(1 for i in report.issues if i.severity.value == "WARNING")

        zip_path: str | None = None
        sha256: str | None = None
        zip_size: int | None = None

        smoke_out = getattr(self, "_current_smoke_out", self._output_dir)
        if not report.has_errors:
            try:
                pkg = PackageBuilder(
                    blueprint=bp,
                    registry=registry,
                    workspace=result5.workspace,
                    run_dir=run_dir,
                    metrics=fm,
                    validation_report=report,
                    output_dir=smoke_out,
                    seed=self._seed,
                ).build()
                zip_path = str(pkg.zip_path)
                sha256 = pkg.zip_sha256
                try:
                    zip_size = Path(pkg.zip_path).stat().st_size
                except OSError:
                    pass
            except PackageBuildError as exc:
                val_errors += 1
                log.error("PackageBuildError en smoke %s: %s", profile.value, exc)

        # Cumplimiento
        flags, fail_reasons = _check_compliance(
            profile=profile_obj,
            fm=fm,
            bp=bp,
            validation_errors=val_errors,
            zip_path=zip_path,
            sha256=sha256,
            per_program=per_program,
        )

        counts = bp.counts
        total_copybooks = counts.total_copybooks if counts else 0
        total_programs_bp = counts.total_programs if counts else 0

        status = _determine_full_status(flags, fail_reasons)

        return SmokeTestResult(
            profile=profile.value,
            unit=unit,
            seed=self._seed,
            status=status,
            reduced_scale=False,
            total_systems=counts.num_systems if counts else 0,
            total_programs=total_programs_bp,
            total_copybooks=total_copybooks,
            total_jcl=counts.num_jobs if counts else 0,
            total_procs=counts.num_procs if counts else 0,
            total_tables=counts.num_tables if counts else 0,
            total_rules=counts.num_rules if counts else 0,
            total_loc=fm.total_business_loc,
            median_cyclomatic=fm.median_cyclomatic,
            total_coupling=sum(pm.coupling for sys_m in fm.systems for pm in sys_m.programs),
            package_score=fm.package_score,
            calculated_complexity=fm.package_classification.value,
            requested_complexity=profile.value,
            coincide=flags["coincide"],
            program_target_loc_met=flags["program_target_loc_met"],
            package_loc_range_met=flags["package_loc_range_met"],
            system_cyclomatic_range_met=flags["system_cyclomatic_range_met"],
            system_coupling_range_met=flags["system_coupling_range_met"],
            quantity_matrix_met=flags["quantity_matrix_met"],
            package_generated=flags["package_generated"],
            package_validated=flags["package_validated"],
            validation_errors=val_errors,
            validation_warnings=val_warnings,
            zip_path=zip_path,
            zip_size_bytes=zip_size,
            sha256=sha256,
            per_program_metrics=per_program,
            fail_reasons=fail_reasons,
            duration_seconds=time.monotonic() - t0,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _load_blueprint(path: Path) -> PackageBlueprint:
        data = json.loads(path.read_text(encoding="utf-8"))
        return PackageBlueprint.model_validate(data)

    @staticmethod
    def _extract_per_program(
        fm: PackageMetrics,
        profile: ComplexityProfile,
    ) -> list[SmokeProgramMetrics]:
        result = []
        for sys_m in fm.systems:
            for pm in sys_m.programs:
                loc_ok = pm.loc_status == MetricStatus.IN_RANGE
                cyc_ok = pm.cyclomatic_status == MetricStatus.IN_RANGE
                result.append(
                    SmokeProgramMetrics(
                        physical_name=pm.physical_name,
                        loc=pm.business_loc,
                        cyclomatic=pm.cyclomatic,
                        coupling=pm.coupling,
                        loc_in_range=loc_ok,
                        cyclomatic_in_range=cyc_ok,
                    )
                )
        return result
