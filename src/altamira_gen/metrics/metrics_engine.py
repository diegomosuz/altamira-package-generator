"""Motor de métricas: analiza artefactos COBOL generados y produce PackageMetrics.

Las métricas se calculan siempre desde los archivos en disco, nunca desde valores
declarados por el LLM en el blueprint. Esto garantiza que LOC, ciclomática y acoplamiento
reflejan exactamente lo que está en el paquete, detectando discrepancias con los targets
del blueprint (que activan el ciclo de expansión en Fase 6).

Definiciones:
- LOC de negocio: líneas COBOL con lógica (excluye vacías, comentarios, COPY, DCLGEN).
- Ciclomática: 1 + cantidad de IF, WHEN, UNTIL, VARYING, SEARCH, ON SIZE ERROR,
  INVALID KEY, AT END por programa.
- Acoplamiento: número de destinos distintos (CALL, tablas DB2, datasets VSAM, colas MQ).
  Múltiples referencias al mismo destino cuentan una sola vez.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint, ProgramBlueprint
from altamira_gen.domain.models import ComplexityProfile
from altamira_gen.metrics.aggregator import median_int_list
from altamira_gen.metrics.classifier import (
    classify_package_multidim,
    classify_program_by_loc,
    classify_system_multidim,
)
from altamira_gen.metrics.coupling_analyzer import coupling
from altamira_gen.metrics.cyclomatic_analyzer import cyclomatic
from altamira_gen.metrics.loc_analyzer import analyze_lines
from altamira_gen.metrics.models import (
    MetricDeviation,
    MetricStatus,
    PackageMetrics,
    ProgramMetrics,
    SystemMetrics,
)
from altamira_gen.registry.artifact_registry import ArtifactRegistry

log = logging.getLogger(__name__)


def _status(actual: int, target_min: int, target_max: int) -> MetricStatus:
    if actual < target_min:
        return MetricStatus.BELOW
    if actual > target_max:
        return MetricStatus.ABOVE
    return MetricStatus.IN_RANGE


class MetricsEngine:
    """Calcula PackageMetrics desde los artefactos COBOL en disco."""

    def __init__(
        self,
        blueprint: PackageBlueprint,
        registry: ArtifactRegistry,
        workspace: Path,
        profile: ComplexityProfile,
        iteration: int = 0,
    ) -> None:
        self._bp = blueprint
        self._registry = registry
        self._ws = workspace
        self._profile = profile
        self._iteration = iteration
        self._table_names: frozenset[str] = frozenset(
            tbl.physical_name.upper()
            for sys in blueprint.systems
            for tbl in sys.tables
        )

    def compute(self) -> PackageMetrics:
        """Analiza todos los programas COBOL del blueprint y retorna PackageMetrics."""
        system_metrics_list: list[SystemMetrics] = []

        for sys in self._bp.systems:
            prog_metrics = [self._compute_program(pgm) for pgm in sys.programs]
            sys_m = self._build_system_metrics(sys.id, prog_metrics)
            system_metrics_list.append(sys_m)

        return self._build_package_metrics(system_metrics_list)

    # ------------------------------------------------------------------
    # Métricas por programa
    # ------------------------------------------------------------------

    def _compute_program(self, pgm: ProgramBlueprint) -> ProgramMetrics:
        entry = self._registry.get_program(pgm.id)
        path = self._ws / entry.relative_path

        if not path.exists():
            log.warning("Archivo COBOL no encontrado: %s", path)
            return self._zero_metrics(pgm)

        lines = path.read_text(encoding="utf-8").splitlines()
        phys, logical, biz = analyze_lines(lines)
        cyc = cyclomatic(lines)
        coup_count, _ = coupling(lines, self._table_names)

        prof = self._profile
        # Use blueprint target_loc as min when specified
        bp_target = pgm.target_loc if pgm.target_loc > 0 else 0
        loc_min = (
            max(prof.loc_per_program.min, bp_target) if bp_target else prof.loc_per_program.min
        )
        loc_max = prof.loc_per_program.max
        cyc_min = prof.cyclomatic_per_program.min
        cyc_max = prof.cyclomatic_per_program.max
        coup_min = prof.coupling_per_program.min
        coup_max = prof.coupling_per_program.max

        return ProgramMetrics(
            program_id=pgm.id,
            physical_name=pgm.physical_name,
            physical_loc=phys,
            logical_loc=logical,
            business_loc=biz,
            cyclomatic=cyc,
            coupling=coup_count,
            target_loc_min=loc_min,
            target_loc_max=loc_max,
            target_cyclomatic_min=cyc_min,
            target_cyclomatic_max=cyc_max,
            target_coupling_min=coup_min,
            target_coupling_max=coup_max,
            loc_status=_status(biz, loc_min, loc_max),
            cyclomatic_status=_status(cyc, cyc_min, cyc_max),
            coupling_status=_status(coup_count, coup_min, coup_max),
        )

    def _zero_metrics(self, pgm: ProgramBlueprint) -> ProgramMetrics:
        prof = self._profile
        return ProgramMetrics(
            program_id=pgm.id,
            physical_name=pgm.physical_name,
            physical_loc=0,
            logical_loc=0,
            business_loc=0,
            cyclomatic=1,
            coupling=0,
            target_loc_min=prof.loc_per_program.min,
            target_loc_max=prof.loc_per_program.max,
            target_cyclomatic_min=prof.cyclomatic_per_program.min,
            target_cyclomatic_max=prof.cyclomatic_per_program.max,
            target_coupling_min=prof.coupling_per_program.min,
            target_coupling_max=prof.coupling_per_program.max,
            loc_status=MetricStatus.BELOW,
            cyclomatic_status=MetricStatus.BELOW,
            coupling_status=MetricStatus.BELOW,
        )

    # ------------------------------------------------------------------
    # Métricas por sistema
    # ------------------------------------------------------------------

    def _build_system_metrics(
        self, system_id: str, programs: list[ProgramMetrics]
    ) -> SystemMetrics:
        locs = [p.business_loc for p in programs]
        cycs = [p.cyclomatic for p in programs]
        coups = [p.coupling for p in programs]
        pgm_levels = [classify_program_by_loc(p.business_loc) for p in programs]
        median_cyc = int(median_int_list(cycs))

        return SystemMetrics(
            system_id=system_id,
            programs=programs,
            median_loc=median_int_list(locs),
            median_cyclomatic=median_int_list(cycs),
            median_coupling=median_int_list(coups),
            complexity=classify_system_multidim(pgm_levels, median_cyc),
        )

    # ------------------------------------------------------------------
    # Métricas de paquete
    # ------------------------------------------------------------------

    def _build_package_metrics(self, systems: list[SystemMetrics]) -> PackageMetrics:
        all_programs = [pm for sys in systems for pm in sys.programs]

        total_loc = sum(pm.business_loc for pm in all_programs)
        total_coupling = sum(pm.coupling for pm in all_programs)
        all_locs = [pm.business_loc for pm in all_programs]
        all_cycs = [pm.cyclomatic for pm in all_programs]

        median_cyc = int(median_int_list(all_cycs))
        pkg_level, score = classify_package_multidim(total_loc, median_cyc)
        deviations = self._compute_deviations(all_programs)

        return PackageMetrics(
            blueprint_id=self._bp.id,
            run_id=self._bp.run_id,
            complexity_requested=self._bp.complexity,
            systems=systems,
            total_programs=len(all_programs),
            total_business_loc=total_loc,
            median_loc=median_int_list(all_locs),
            median_cyclomatic=median_int_list(all_cycs),
            total_coupling=total_coupling,
            package_score=score,
            package_classification=pkg_level,
            deviations=deviations,
            all_in_range=len(deviations) == 0,
            iteration=self._iteration,
            computed_at=datetime.now(UTC),
        )

    def _compute_deviations(self, programs: list[ProgramMetrics]) -> list[MetricDeviation]:
        deviations: list[MetricDeviation] = []
        for pm in programs:
            if pm.loc_status == MetricStatus.BELOW:
                deviations.append(
                    MetricDeviation(
                        metric="loc",
                        program_id=pm.program_id,
                        physical_name=pm.physical_name,
                        actual=pm.business_loc,
                        target_min=pm.target_loc_min,
                        target_max=pm.target_loc_max,
                        status=pm.loc_status,
                    )
                )
            # Cyclomatic: BELOW y ABOVE ambos se rastrean como desviaciones.
            # BELOW → expansor ciclomático actúa.
            # ABOVE → bloquea coincide y activa METRIC-CYCLO-OUT-OF-RANGE.
            if pm.cyclomatic_status != MetricStatus.IN_RANGE:
                deviations.append(
                    MetricDeviation(
                        metric="cyclomatic",
                        program_id=pm.program_id,
                        physical_name=pm.physical_name,
                        actual=pm.cyclomatic,
                        target_min=pm.target_cyclomatic_min,
                        target_max=pm.target_cyclomatic_max,
                        status=pm.cyclomatic_status,
                    )
                )
            if pm.coupling_status == MetricStatus.BELOW:
                deviations.append(
                    MetricDeviation(
                        metric="coupling",
                        program_id=pm.program_id,
                        physical_name=pm.physical_name,
                        actual=pm.coupling,
                        target_min=pm.target_coupling_min,
                        target_max=pm.target_coupling_max,
                        status=pm.coupling_status,
                    )
                )
        return deviations
