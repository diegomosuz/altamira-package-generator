"""BusinessRuleTraceabilityValidator: cada regla trazada a COBOL y XML."""

import re

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

# IF, EVALUATE (como puntos de trazabilidad)
_DECISION_STMT = re.compile(r"\b(IF|EVALUATE)\b", re.IGNORECASE)


def _err(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    file: str | None = None,
    artifact_id: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.TRACEABILITY,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class BusinessRuleTraceabilityValidator:
    """Verifica que cada regla de negocio esté trazada a COBOL y XML."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace
        bp = ctx.blueprint

        # Leer todos los programas una sola vez
        program_contents: dict[str, str] = {}
        for entry in ctx.registry.all_programs():
            file_path = ws / entry.relative_path
            if file_path.is_file():
                try:
                    program_contents[entry.logical_id] = (
                        file_path.read_text(encoding="utf-8")
                    )
                except OSError:
                    pass

        # Leer todos los XMLs de validación
        validation_contents: dict[str, str] = {}
        for val_entry in ctx.registry.all_of_type(ArtifactType.VALIDACION):
            vp = ws / val_entry.relative_path
            if vp.is_file():
                try:
                    validation_contents[val_entry.logical_id] = (
                        vp.read_text(encoding="utf-8")
                    )
                except OSError:
                    pass

        for rule in bp.rules:
            # Regla sin programa asignado → ERROR
            if not rule.program_id:
                issues.append(
                    _err(
                        "TRACE-001",
                        f"Regla {rule.id} no tiene program_id asignado",
                        severity=ValidationSeverity.ERROR,
                        artifact_id=rule.id,
                        suggestion=(
                            "Asignar program_id en el blueprint para "
                            "garantizar trazabilidad"
                        ),
                    )
                )
                continue

            # El programa existe en el registro
            if rule.program_id not in program_contents:
                issues.append(
                    _err(
                        "TRACE-002",
                        f"Regla {rule.id}: programa {rule.program_id!r} "
                        "no tiene archivo COBOL legible",
                        severity=ValidationSeverity.ERROR,
                        artifact_id=rule.id,
                        suggestion="Renderizar el programa COBOL antes de validar",
                    )
                )
                continue

            content = program_contents[rule.program_id]

            # Verificar que el programa tenga al menos un IF/EVALUATE
            if not _DECISION_STMT.search(content):
                issues.append(
                    _err(
                        "TRACE-002",
                        f"Regla {rule.id}: programa {rule.program_id!r} "
                        "no contiene IF ni EVALUATE — sin trazabilidad",
                        severity=ValidationSeverity.WARNING,
                        artifact_id=rule.id,
                        suggestion=(
                            "El programa debe contener al menos un IF o EVALUATE "
                            "para implementar la regla"
                        ),
                    )
                )

            # Verificar que el XML de validación auto-generado exista → ERROR si falta
            try:
                val_id = ctx.registry.val_id_for_rule(rule.id)
            except Exception:
                issues.append(
                    _err(
                        "TRACE-003",
                        f"Regla {rule.id}: no tiene validación XML registrada",
                        severity=ValidationSeverity.ERROR,
                        artifact_id=rule.id,
                        suggestion=(
                            "Registrar la regla en el ArtifactRegistry para "
                            "que se genere su VAL-AR-{MOD}-{NNN}.xml"
                        ),
                    )
                )
                continue

            if val_id not in validation_contents:
                issues.append(
                    _err(
                        "TRACE-003",
                        f"Regla {rule.id}: {val_id!r} no tiene archivo XML legible",
                        severity=ValidationSeverity.ERROR,
                        artifact_id=rule.id,
                        suggestion="Renderizar el XML de validación para esta regla",
                    )
                )

        return issues
