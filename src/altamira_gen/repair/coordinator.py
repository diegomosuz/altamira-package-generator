"""RepairCoordinator: máximo 3 ciclos de validación y reparación.

Desarrollado por el equipo AI Factory Argentina de PwC.

El límite de 3 ciclos evita bucles infinitos cuando una reparación introduce nuevas
inconsistencias. En la práctica, la mayoría de los errores se resuelven en el primer
ciclo (determinístico). Los ciclos siguientes atienden casos donde la corrección de un
error de referencia genera un warning en otro artefacto.

Orden dentro de cada ciclo:
1. Reparaciones determinísticas (referencias, formato, LOC, métricas): sin LLM.
2. Reparaciones semánticas (inconsistencias de lógica de negocio): solo si hay LLM.
3. Re-validar todos los artefactos y recalcular métricas.

Si al terminar el ciclo 3 quedan errores, se retorna el reporte final con los errores
pendientes. El CLI los reporta y sale con exit code 1 sin producir ZIP.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.repair.deterministic import (
    apply_deterministic_repairs,
    plan_deterministic_repairs,
)
from altamira_gen.repair.semantic import apply_semantic_repairs, plan_semantic_repairs
from altamira_gen.validation.models import (
    RepairResult,
    ValidationContext,
    ValidationReport,
)
from altamira_gen.validation.suite import ValidationSuite

if TYPE_CHECKING:
    from altamira_gen.llm.protocol import LLMProvider

log = logging.getLogger(__name__)

_MAX_CYCLES = 3


@dataclass
class RepairCoordinatorResult:
    """Resultado final del coordinador de reparación."""

    final_report: ValidationReport
    repair_results: list[RepairResult] = field(default_factory=list)
    cycles_run: int = 0
    resolved: bool = False


class RepairCoordinator:
    """Orquesta validación → reparación hasta ``max_cycles`` ciclos.

    Si la validación inicial no tiene errores, retorna directamente sin ejecutar
    ningún ciclo de reparación (``cycles_run=0``).
    """

    def __init__(
        self,
        blueprint: PackageBlueprint,
        registry: ArtifactRegistry,
        workspace: Path,
        run_dir: Path,
        suite: ValidationSuite | None = None,
        llm: "LLMProvider | None" = None,
        max_cycles: int = _MAX_CYCLES,
        metrics_path: Path | None = None,
    ) -> None:
        self._bp = blueprint
        self._registry = registry
        self._workspace = workspace
        self._run_dir = run_dir
        self._suite = suite or ValidationSuite()
        self._llm = llm
        self._max_cycles = max_cycles
        self._metrics_path = metrics_path
        self._val_dir = run_dir / "validation"

    def run(self) -> RepairCoordinatorResult:
        """Ejecuta el ciclo de validación / reparación y retorna el resultado."""
        ctx = ValidationContext(
            workspace=self._workspace,
            run_dir=self._run_dir,
            blueprint=self._bp,
            registry=self._registry,
            metrics_path=self._metrics_path,
        )

        repair_results: list[RepairResult] = []
        report = self._suite.run(ctx, cycle=0)
        self._save_report(report, cycle=0)

        if not report.has_errors:
            log.info("Validación inicial: sin errores")
            self._save_final_report(report)
            return RepairCoordinatorResult(
                final_report=report,
                repair_results=[],
                cycles_run=0,
                resolved=True,
            )

        for cycle in range(1, self._max_cycles + 1):
            log.info(
                "Ciclo %d/%d — %d errores pendientes",
                cycle,
                self._max_cycles,
                report.error_count,
            )

            det_actions = plan_deterministic_repairs(report)
            sem_actions = plan_semantic_repairs(report)

            files_modified: list[str] = []
            actions_applied = 0

            # 1. Reparaciones determinísticas
            if det_actions:
                changed = apply_deterministic_repairs(
                    det_actions, self._workspace, self._registry
                )
                files_modified.extend(changed)
                actions_applied += len(changed)

            # 2. Reparaciones semánticas (solo si hay LLM disponible)
            if sem_actions and self._llm is not None:
                changed = apply_semantic_repairs(sem_actions, self._llm)
                files_modified.extend(changed)
                actions_applied += len(changed)

            total_actions = len(det_actions) + len(sem_actions)
            actions_failed = max(0, total_actions - actions_applied)

            # Re-validar
            report = self._suite.run(ctx, cycle=cycle)
            self._save_report(report, cycle=cycle)

            repair_result = RepairResult(
                cycle=cycle,
                actions_attempted=total_actions,
                actions_applied=actions_applied,
                actions_failed=actions_failed,
                files_modified=list(set(files_modified)),
                errors_remaining=report.error_count,
            )
            repair_results.append(repair_result)

            if not report.has_errors:
                log.info("Ciclo %d: todos los errores resueltos", cycle)
                break

        self._save_final_report(report)

        return RepairCoordinatorResult(
            final_report=report,
            repair_results=repair_results,
            cycles_run=len(repair_results),
            resolved=not report.has_errors,
        )

    def _save_report(self, report: ValidationReport, cycle: int) -> None:
        path = self._val_dir / f"cycle-{cycle}-report.json"
        self._suite.save_report(report, path)

    def _save_final_report(self, report: ValidationReport) -> None:
        path = self._run_dir / "validation-report.json"
        self._suite.save_report(report, path)
        log.info(
            "validation-report.json guardado: %d errores, %d warnings",
            report.error_count,
            report.warning_count,
        )
