"""Coordinador de expansión: itera métricas → expansión → re-render hasta max 3 ciclos."""

import logging
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ComplexityProfile
from altamira_gen.expansion.coupling_expander import CouplingExpander
from altamira_gen.expansion.cyclomatic_expander import CyclomaticExpander
from altamira_gen.expansion.loc_expander import LocExpander
from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.metrics.cyclomatic_analyzer import cyclomatic as _measure_cyclomatic
from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.metrics.models import MetricStatus, PackageMetrics
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.cobol_renderer import render_cobol

log = logging.getLogger(__name__)

# Orden de expansión: acoplamiento → ciclomática → LOC
_EXPANSION_ORDER = ["coupling", "cyclomatic", "loc"]


class ExpansionCoordinator:
    """Orquesta hasta max_iterations ciclos de métricas + expansión."""

    def __init__(
        self,
        blueprint: PackageBlueprint,
        registry: ArtifactRegistry,
        workspace: Path,
        profile: ComplexityProfile,
        models: dict[str, ProgramSemanticModel],
        seed: int = 0,
        max_iterations: int = 3,
    ) -> None:
        self._bp = blueprint
        self._registry = registry
        self._ws = workspace
        self._profile = profile
        self._models = dict(models)
        self._seed = seed
        self._max_iterations = max_iterations

        self._loc_exp = LocExpander()
        self._cyc_exp = CyclomaticExpander()
        self._coup_exp = CouplingExpander(registry)

    def run(self, run_dir: Path) -> PackageMetrics:
        """Expande los programas bajo el mínimo del perfil hasta que todo esté en rango.

        Guarda metrics/iteration-N.json tras cada iteración.
        Retorna las métricas de la última iteración ejecutada.

        Criterio de parada: no quedan desviaciones BELOW que expandir.
        Las desviaciones ABOVE (ciclomática excesiva) no se corrigen aquí;
        se rastrean en deviations y bloquean coincide + packaging vía el validador.
        """
        metrics_dir = run_dir / "metrics"
        metrics_dir.mkdir(parents=True, exist_ok=True)

        last_metrics: PackageMetrics | None = None
        expanded_last = False

        for iteration in range(1, self._max_iterations + 1):
            engine = MetricsEngine(
                blueprint=self._bp,
                registry=self._registry,
                workspace=self._ws,
                profile=self._profile,
                iteration=iteration,
            )
            metrics = engine.compute()
            last_metrics = metrics

            # Guardar métricas de iteración
            iter_path = metrics_dir / f"iteration-{iteration}.json"
            iter_path.write_text(
                metrics.model_dump_json(indent=2), encoding="utf-8"
            )

            below_count = sum(
                1 for d in metrics.deviations if d.status == MetricStatus.BELOW
            )
            above_count = sum(
                1 for d in metrics.deviations if d.status == MetricStatus.ABOVE
            )
            log.info(
                "Iteración %d: %d programas, %d BELOW, %d ABOVE",
                iteration,
                metrics.total_programs,
                below_count,
                above_count,
            )

            if below_count == 0:
                log.info(
                    "Sin desviaciones BELOW en iteración %d — terminando expansión",
                    iteration,
                )
                expanded_last = False
                break

            self._expand_below(metrics)
            expanded_last = True

        # Si la última acción fue expand, re-calcular para reflejar el estado final
        if expanded_last or last_metrics is None:
            engine = MetricsEngine(
                blueprint=self._bp,
                registry=self._registry,
                workspace=self._ws,
                profile=self._profile,
                iteration=self._max_iterations,
            )
            last_metrics = engine.compute()

        return last_metrics

    # ------------------------------------------------------------------
    # Expansión por desviaciones
    # ------------------------------------------------------------------

    def _expand_below(self, metrics: PackageMetrics) -> None:
        """Expande todos los programas con métricas BELOW (ignora ABOVE)."""
        below_devs = [d for d in metrics.deviations if d.status == MetricStatus.BELOW]

        # Agrupar desviaciones BELOW por programa en el orden definido
        deviations_by_program: dict[str, list] = {}
        for dev in below_devs:
            deviations_by_program.setdefault(dev.program_id, []).append(dev)

        for program_id, devs in deviations_by_program.items():
            model = self._models.get(program_id)
            if model is None:
                log.warning("Modelo no encontrado para expansión: %s", program_id)
                continue

            # Ordenar: coupling → cyclomatic → loc
            sorted_devs = sorted(
                devs, key=lambda d: _EXPANSION_ORDER.index(d.metric)
            )

            coupling_expanded = False
            for dev in sorted_devs:
                if dev.metric == "coupling":
                    self._coup_exp.expand(
                        model, program_id, dev.actual, dev.target_min
                    )
                    coupling_expanded = True
                elif dev.metric == "cyclomatic":
                    # El template COBOL añade un IF SQLCODE por cada SQL del CouplingExpander.
                    # Re-renderizar y re-medir la ciclomática actual cuando el coupling
                    # expandió el modelo en esta misma iteración para evitar sobrepasar target_max.
                    current_cyc = dev.actual
                    if coupling_expanded:
                        self._rerender(program_id, model)
                        entry = self._registry.get_program(program_id)
                        path = self._ws / entry.relative_path
                        lines = path.read_text(encoding="utf-8").splitlines()
                        current_cyc = _measure_cyclomatic(lines)
                    self._cyc_exp.expand(
                        model, current_cyc, dev.target_min, dev.target_max
                    )
                elif dev.metric == "loc":
                    self._loc_exp.expand(model, dev.actual, dev.target_min)

            # Re-renderizar solo este programa (incluye todos los cambios de esta iteración)
            self._rerender(program_id, model)

    def _rerender(self, program_id: str, model: ProgramSemanticModel) -> None:
        entry = self._registry.get_program(program_id)
        path = self._ws / entry.relative_path
        render_cobol(model, path)
        log.debug("Re-renderizado: %s", path.name)
