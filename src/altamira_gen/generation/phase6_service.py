"""Servicio de orquestación Fase 6: workspace → métricas → expansión → metrics.json."""

import logging
from dataclasses import dataclass
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import ComplexityProfile
from altamira_gen.expansion.coordinator import ExpansionCoordinator
from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.metrics.models import PackageMetrics
from altamira_gen.registry.artifact_registry import ArtifactRegistry

log = logging.getLogger(__name__)


@dataclass
class Phase6Result:
    metrics: PackageMetrics
    initial_metrics: PackageMetrics
    metrics_path: Path
    iterations_run: int
    all_in_range: bool


class Phase6Service:
    """Ejecuta el ciclo de métricas y expansión y persiste metrics.json."""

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
        self._models = models
        self._seed = seed
        self._max_iterations = max_iterations

    def run(self, run_dir: Path) -> Phase6Result:
        """Calcula métricas, expande si es necesario y guarda metrics.json."""
        # Medición inicial para conocer el punto de partida
        initial_engine = MetricsEngine(
            blueprint=self._bp,
            registry=self._registry,
            workspace=self._ws,
            profile=self._profile,
            iteration=0,
        )
        initial_metrics = initial_engine.compute()
        log.info(
            "Métricas iniciales: %d programas, %d desviaciones",
            initial_metrics.total_programs,
            len(initial_metrics.deviations),
        )

        if initial_metrics.all_in_range:
            log.info("Todas las métricas en rango — no se requiere expansión")
            final_metrics = initial_metrics
            iterations_run = 0
        else:
            coordinator = ExpansionCoordinator(
                blueprint=self._bp,
                registry=self._registry,
                workspace=self._ws,
                profile=self._profile,
                models=self._models,
                seed=self._seed,
                max_iterations=self._max_iterations,
            )
            final_metrics = coordinator.run(run_dir)
            iterations_run = final_metrics.iteration

        # Persistir metrics.json en el run_dir
        run_dir.mkdir(parents=True, exist_ok=True)
        metrics_path = run_dir / "metrics.json"
        metrics_path.write_text(
            final_metrics.model_dump_json(indent=2), encoding="utf-8"
        )
        log.info("metrics.json escrito: %s", metrics_path)

        return Phase6Result(
            metrics=final_metrics,
            initial_metrics=initial_metrics,
            metrics_path=metrics_path,
            iterations_run=iterations_run,
            all_in_range=final_metrics.all_in_range,
        )
