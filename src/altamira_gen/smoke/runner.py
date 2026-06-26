"""SmokeTestRunner: ejecuta la pipeline Fase 5-8 para cada perfil de complejidad.

Estados de resultado:
  PASS         — pipeline completa, todas las condiciones de perfil cumplidas.
  FAIL         — pipeline completa, al menos una condición incumplida.
  REDUCED_ONLY — prueba técnica reducida (Fases 5-6 sin packaging); no certifica el perfil.
  SKIPPED      — no ejecutada.
  ERROR        — fallo técnico inesperado.

REDUCED_ONLY nunca incrementa profiles_passed en el reporte consolidado.
overall_status=PASS solo cuando todos los perfiles full-scale tienen status=PASS.
"""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import time
from dataclasses import dataclass, field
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
    """Verifica el cumplimiento de las 14 condiciones de PASS.

    Retorna (flags_dict, fail_reasons).
    Nunca fabrica métricas: solo lee fm (PackageMetrics) y bp (PackageBlueprint).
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

    # 3. Ciclomática por sistema: la mediana del paquete debe clasificar >= nivel solicitado
    median_cyc = int(fm.median_cyclomatic)
    cyc_level = classify_by_cyclomatic(median_cyc)
    system_cyclomatic_range_met = _LEVEL_ORDER[cyc_level] >= _LEVEL_ORDER[requested]
    if not system_cyclomatic_range_met:
        fail.append(
            f"system_cyclomatic_range_met=False: mediana ciclomática={fm.median_cyclomatic} "
            f"clasifica como {cyc_level} (requerido >={requested}); "
            f"se necesita mediana >26 para MEDIA, >50 para ALTA, >110 para MUY_ALTA"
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

    # 5. Matriz de cantidades
    if bp.counts is None:
        fail.append("quantity_matrix_met=False: blueprint.counts es None")
        return {
            "program_target_loc_met": program_target_loc_met,
            "package_loc_range_met": package_loc_range_met,
            "system_cyclomatic_range_met": system_cyclomatic_range_met,
            "system_coupling_range_met": system_coupling_range_met,
            "quantity_matrix_met": False,
            "package_generated": False,
            "package_validated": False,
            "coincide": False,
        }, fail
    counts = bp.counts
    qty_ok = True

    if not profile.systems.contains(counts.num_systems):
        qty_ok = False
        fail.append(
            f"quantity_matrix_met=False: sistemas={counts.num_systems} "
            f"fuera de [{profile.systems.min},{profile.systems.max}]"
        )
    for i, n in enumerate(counts.programs_per_system):
        if not profile.programs_per_system.contains(n):
            qty_ok = False
            fail.append(
                f"quantity_matrix_met=False: programas_sistema[{i}]={n} "
                f"fuera de [{profile.programs_per_system.min},{profile.programs_per_system.max}]"
            )
    for i, n in enumerate(counts.copybooks_per_system):
        if not profile.copybooks_per_system.contains(n):
            qty_ok = False
            fail.append(
                f"quantity_matrix_met=False: copybooks_sistema[{i}]={n} "
                f"fuera de [{profile.copybooks_per_system.min},{profile.copybooks_per_system.max}]"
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
            fail.append(f"package_validated=False: {validation_errors} error(es) de validación")

    # 8. Complejidad calculada coincide con la solicitada
    coincide = fm.package_classification == requested
    if not coincide:
        fail.append(
            f"coincide=False: clasificación calculada={fm.package_classification} "
            f"!= solicitada={requested}"
        )

    flags: dict[str, bool] = {
        "program_target_loc_met": program_target_loc_met,
        "package_loc_range_met": package_loc_range_met,
        "system_cyclomatic_range_met": system_cyclomatic_range_met,
        "system_coupling_range_met": system_coupling_range_met,
        "quantity_matrix_met": quantity_matrix_met,
        "package_generated": package_generated,
        "package_validated": package_validated,
        "coincide": coincide,
    }
    return flags, fail


def _determine_full_status(flags: dict[str, bool], fail_reasons: list[str]) -> str:
    """PASS solo si todas las condiciones se cumplen. Nunca para reduced_scale."""
    return STATUS_PASS if all(flags.values()) and not fail_reasons else STATUS_FAIL


# ---------------------------------------------------------------------------
# Runner principal
# ---------------------------------------------------------------------------


class SmokeTestRunner:
    """Ejecuta smoke tests fixture-based para los cuatro perfiles de complejidad."""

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
        self._alta_bp = fx / "blueprints" / "tarjetas_alta_smoke.json"
        self._muy_alta_bp = fx / "blueprints" / "pagos_muy_alta_smoke.json"

    def run(self, profiles: list[str]) -> list[SmokeTestResult]:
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
    # Pipeline completa (BAJA / MEDIA)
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

    def _run_full(
        self,
        profile: ComplexityLevel,
        unit: str,
        blueprint_path: Path,
        semantic_fixtures: Path,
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
        semantic_fixtures: Path,
        tmpdir: Path,
    ) -> SmokeTestResult:
        t0 = time.monotonic()
        run_dir = tmpdir / "run"
        workspace = tmpdir / "workspace"
        run_dir.mkdir(parents=True)

        bp = self._load_blueprint(blueprint_path)
        registry = ArtifactRegistry(bp)
        profile_obj = ComplexityProfileRepository().get(profile)

        # Fase 5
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

        if not report.has_errors:
            try:
                pkg = PackageBuilder(
                    blueprint=bp,
                    registry=registry,
                    workspace=result5.workspace,
                    run_dir=run_dir,
                    metrics=fm,
                    validation_report=report,
                    output_dir=self._output_dir,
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

        # Cantidades reales (bp.counts ya validado en _check_compliance)
        counts = bp.counts
        total_copybooks = sum(counts.copybooks_per_system) if counts else 0
        total_programs_bp = sum(counts.programs_per_system) if counts else 0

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
    # Pipeline reducida (ALTA / MUY_ALTA) — Fases 5-6 sin packaging
    # Resultado siempre REDUCED_ONLY: no certifica el perfil.
    # ------------------------------------------------------------------

    def _run_alta(self) -> SmokeTestResult:
        return self._run_reduced(
            profile=ComplexityLevel.ALTA,
            unit="Tarjetas de Crédito",
            blueprint_path=self._alta_bp,
        )

    def _run_muy_alta(self) -> SmokeTestResult:
        return self._run_reduced(
            profile=ComplexityLevel.MUY_ALTA,
            unit="Pagos",
            blueprint_path=self._muy_alta_bp,
        )

    def _run_reduced(
        self,
        profile: ComplexityLevel,
        unit: str,
        blueprint_path: Path,
    ) -> SmokeTestResult:
        t0 = time.monotonic()
        tmpdir = Path(tempfile.mkdtemp(prefix="alt_smoke_"))
        try:
            return self._execute_reduced(
                profile=profile,
                unit=unit,
                blueprint_path=blueprint_path,
                tmpdir=tmpdir,
                t0=t0,
            )
        except Exception as exc:
            log.exception("Pipeline reducida %s falló", profile.value)
            return SmokeTestResult(
                profile=profile.value,
                unit=unit,
                seed=self._seed,
                status=STATUS_ERROR,
                reduced_scale=True,
                error_messages=[str(exc)],
                duration_seconds=time.monotonic() - t0,
            )
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _execute_reduced(
        self,
        profile: ComplexityLevel,
        unit: str,
        blueprint_path: Path,
        tmpdir: Path,
        t0: float,
    ) -> SmokeTestResult:
        run_dir = tmpdir / "run"
        workspace = tmpdir / "workspace"
        run_dir.mkdir(parents=True)

        bp = self._load_blueprint(blueprint_path)
        registry = ArtifactRegistry(bp)
        profile_obj = ComplexityProfileRepository().get(profile)

        # Fase 5 sin fixtures — usa _build_deterministic
        svc5 = Phase5Service(
            blueprint=bp,
            run_dir=run_dir,
            fixture_dir=None,
            seed=self._seed,
            workspace_dir=workspace,
        )
        result5 = svc5.run()

        # Fase 6 — expansión hasta targets del blueprint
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

        # Métricas por programa (verificación técnica, no certifica perfil completo)
        per_prog_notes = []
        for p in per_program:
            ok_loc = "OK" if p.loc_in_range else "FUERA-RANGO"
            ok_cyc = "OK" if p.cyclomatic_in_range else "FUERA-RANGO"
            per_prog_notes.append(
                f"{p.physical_name}: LOC={p.loc}[{ok_loc}] cyc={p.cyclomatic}[{ok_cyc}]"
            )

        total_coupling = sum(pm.coupling for sys_m in fm.systems for pm in sys_m.programs)

        counts = bp.counts
        return SmokeTestResult(
            profile=profile.value,
            unit=unit,
            seed=self._seed,
            status=STATUS_REDUCED_ONLY,
            reduced_scale=True,
            total_systems=counts.num_systems if counts else 0,
            total_programs=sum(counts.programs_per_system) if counts else 0,
            total_copybooks=sum(counts.copybooks_per_system) if counts else 0,
            total_jcl=counts.num_jobs if counts else 0,
            total_procs=counts.num_procs if counts else 0,
            total_tables=counts.num_tables if counts else 0,
            total_rules=counts.num_rules if counts else 0,
            total_loc=fm.total_business_loc,
            median_cyclomatic=fm.median_cyclomatic,
            total_coupling=total_coupling,
            package_score=fm.package_score,
            calculated_complexity=fm.package_classification.value,
            requested_complexity=profile.value,
            coincide=fm.package_classification == fm.complexity_requested,
            # Flags de cumplimiento parcial (solo técnico, no certifican el perfil)
            program_target_loc_met=all(p.loc_in_range for p in per_program),
            package_loc_range_met=False,   # no aplica: sin pipeline completa
            system_cyclomatic_range_met=False,  # no aplica: escala reducida
            system_coupling_range_met=False,    # no aplica: escala reducida
            quantity_matrix_met=False,          # no aplica: escala reducida
            package_generated=False,
            package_validated=False,
            per_program_metrics=per_program,
            fail_reasons=[
                "reduced_scale=True: esta prueba no certifica el perfil completo. "
                "Se requiere pipeline completa (Fases 5-8) con fixture a escala real.",
                f"Escala reducida: {len(per_program)} programa(s) de "
                f"[{profile_obj.programs_per_system.min}–"
                f"{profile_obj.programs_per_system.max}] requeridos por sistema.",
                "Métricas por programa (verificación técnica):",
                *per_prog_notes,
            ],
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
