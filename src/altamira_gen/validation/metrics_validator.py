"""MetricsValidator: verifica que metrics.json exista y sea consistente."""

import json
import logging

from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

log = logging.getLogger(__name__)

# Tolerancia de ±20 % para métricas recalculadas
_TOLERANCE = 0.20


def _err(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    file: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.METRICS,
        message=msg,
        file=file,
        suggestion=suggestion,
    )


class MetricsValidator:
    """Verifica existencia y coherencia de metrics.json."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []

        # Buscar metrics.json en run_dir o en la ruta explícita
        metrics_path = ctx.metrics_path or (ctx.run_dir / "metrics.json")
        if not metrics_path.is_file():
            issues.append(
                _err(
                    "METR-001",
                    f"metrics.json no encontrado en {metrics_path}",
                    file=str(metrics_path),
                    severity=ValidationSeverity.WARNING,
                    suggestion=(
                        "Ejecutar Phase6Service.run() antes de validar métricas"
                    ),
                )
            )
            return issues

        try:
            stored = json.loads(metrics_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            issues.append(
                _err(
                    "METR-001",
                    f"metrics.json no es JSON válido: {exc}",
                    file=str(metrics_path),
                    suggestion="Regenerar metrics.json con Phase6Service",
                )
            )
            return issues

        stored_loc = stored.get("total_business_loc", 0)

        # Recalcular métricas ligeras para comparar LOC
        try:
            from altamira_gen.planning.complexity_profiles import (
                ComplexityProfileRepository,
            )

            profile = ComplexityProfileRepository().get(ctx.blueprint.complexity)
            engine = MetricsEngine(
                blueprint=ctx.blueprint,
                registry=ctx.registry,
                workspace=ctx.workspace,
                profile=profile,
            )
            current = engine.compute()
            current_loc = current.total_business_loc
        except Exception as exc:
            log.warning("No se pudo recalcular métricas: %s", exc)
            return issues

        if stored_loc > 0 and current_loc > 0:
            deviation = abs(current_loc - stored_loc) / max(stored_loc, 1)
            if deviation > _TOLERANCE:
                issues.append(
                    _err(
                        "METR-002",
                        f"LOC almacenada ({stored_loc}) difiere en "
                        f"{deviation:.0%} respecto al actual ({current_loc})",
                        severity=ValidationSeverity.WARNING,
                        file=str(metrics_path),
                        suggestion=(
                            "Regenerar metrics.json para sincronizar con los "
                            "artefactos actuales"
                        ),
                    )
                )

        return issues
