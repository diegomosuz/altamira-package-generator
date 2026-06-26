"""SmokeTestRunner: ejecuta la pipeline Fase 5-8 para cada perfil de complejidad.

Para BAJA/MEDIA: pipeline completa (Fases 5-8), ZIP generado.
Para ALTA/MUY_ALTA: pipeline reducida (Fases 5-6), sin packaging.
No realiza llamadas a proveedores LLM reales.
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
from altamira_gen.metrics.models import MetricStatus, PackageMetrics
from altamira_gen.packaging.package_builder import PackageBuilder, PackageBuildError
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.suite import ValidationSuite

log = logging.getLogger(__name__)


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
    status: str  # "PASS" | "FAIL" | "ERROR"
    reduced_scale: bool
    total_programs: int
    per_program_metrics: list[SmokeProgramMetrics] = field(default_factory=list)
    zip_path: str | None = None
    sha256: str | None = None
    error_messages: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0

    def as_dict(self) -> dict:
        return {
            "profile": self.profile,
            "unit": self.unit,
            "seed": self.seed,
            "status": self.status,
            "reduced_scale": self.reduced_scale,
            "total_programs": self.total_programs,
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
            "zip_path": self.zip_path,
            "sha256": self.sha256,
            "error_messages": self.error_messages,
            "duration_seconds": round(self.duration_seconds, 2),
        }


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
                        status="ERROR",
                        reduced_scale=False,
                        total_programs=0,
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
                    status="ERROR",
                    reduced_scale=False,
                    total_programs=0,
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
                status="ERROR",
                reduced_scale=False,
                total_programs=0,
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
        errors: list[str] = []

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
        if report.has_errors:
            for issue in report.errors():
                errors.append(f"[{issue.code}] {issue.message}")

        zip_path = None
        sha256 = None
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
            except PackageBuildError as exc:
                errors.append(f"PackageBuildError: {exc}")

        all_in_range = all(p.loc_in_range and p.cyclomatic_in_range for p in per_program)
        status = "PASS" if not errors and all_in_range else "FAIL"

        return SmokeTestResult(
            profile=profile.value,
            unit=unit,
            seed=self._seed,
            status=status,
            reduced_scale=False,
            total_programs=fm.total_programs,
            per_program_metrics=per_program,
            zip_path=zip_path,
            sha256=sha256,
            error_messages=errors,
            duration_seconds=time.monotonic() - t0,
        )

    # ------------------------------------------------------------------
    # Pipeline reducida (ALTA / MUY_ALTA) — Fases 5-6 sin packaging
    # ------------------------------------------------------------------

    def _run_alta(self) -> SmokeTestResult:
        return self._run_reduced(
            profile=ComplexityLevel.ALTA,
            unit="Tarjetas",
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
                status="ERROR",
                reduced_scale=True,
                total_programs=0,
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
        all_in_range = all(p.loc_in_range and p.cyclomatic_in_range for p in per_program)
        status = "PASS" if all_in_range else "FAIL"

        return SmokeTestResult(
            profile=profile.value,
            unit=unit,
            seed=self._seed,
            status=status,
            reduced_scale=True,
            total_programs=fm.total_programs,
            per_program_metrics=per_program,
            zip_path=None,
            sha256=None,
            error_messages=(
                [] if all_in_range
                else [
                    f"{p.physical_name}: LOC={p.loc} {'OK' if p.loc_in_range else 'FUERA-RANGO'} "
                    f"cyc={p.cyclomatic} {'OK' if p.cyclomatic_in_range else 'FUERA-RANGO'}"
                    for p in per_program
                    if not p.loc_in_range or not p.cyclomatic_in_range
                ]
            ),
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
