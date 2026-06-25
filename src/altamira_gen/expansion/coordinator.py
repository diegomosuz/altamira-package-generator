"""Coordinador de expansión: itera métricas → expansión → re-render hasta max 3 ciclos."""

import logging
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ComplexityProfile
from altamira_gen.expansion.coupling_expander import CouplingExpander
from altamira_gen.expansion.cyclomatic_expander import CyclomaticExpander
from altamira_gen.expansion.loc_expander import LocExpander
from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.metrics.models import PackageMetrics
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
        """
        metrics_dir = run_dir / "metrics"
        metrics_dir.mkdir(parents=True, exist_ok=True)

        last_metrics: PackageMetrics | None = None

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
            log.info(
                "Iteración %d: %d programas, %d desviaciones",
                iteration,
                metrics.total_programs,
                len(metrics.deviations),
            )

            if metrics.all_in_range:
                log.info("Todas las métricas en rango en iteración %d", iteration)
                break

            self._expand_below(metrics)

        # Si se agotaron las iteraciones sin alcanzar el rango, calcular métricas finales
        if last_metrics is None or not last_metrics.all_in_range:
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
        """Expande todos los programas con al menos una métrica BELOW."""
        # Agrupar desviaciones por programa en el orden definido
        deviations_by_program: dict[str, list] = {}
        for dev in metrics.deviations:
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

            for dev in sorted_devs:
                if dev.metric == "coupling":
                    self._coup_exp.expand(
                        model, program_id, dev.actual, dev.target_min
                    )
                elif dev.metric == "cyclomatic":
                    self._cyc_exp.expand(model, dev.actual, dev.target_min)
                elif dev.metric == "loc":
                    self._loc_exp.expand(model, dev.actual, dev.target_min)

            # Re-renderizar solo este programa
            self._rerender(program_id, model)

    def _rerender(self, program_id: str, model: ProgramSemanticModel) -> None:
        entry = self._registry.get_program(program_id)
        path = self._ws / entry.relative_path
        render_cobol(model, path)
        log.debug("Re-renderizado: %s", path.name)
