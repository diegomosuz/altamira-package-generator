"""AltamiraRepositoryValidator: operativas, diálogos, validaciones, mapeo."""

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)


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
        category=ValidationCategory.REPOSITORY,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class AltamiraRepositoryValidator:
    """Verifica coherencia del repositorio Altamira (03-repositorio)."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace
        bp = ctx.blueprint

        # Cada flujo online → operativa XML
        for ope_entry in ctx.registry.all_of_type(ArtifactType.OPERATIVA):
            ope_path = ws / ope_entry.relative_path
            if not ope_path.is_file():
                issues.append(
                    _err(
                        "REPO-001",
                        f"Operativa faltante para flujo online: "
                        f"{ope_entry.relative_path}",
                        file=ope_entry.relative_path,
                        artifact_id=ope_entry.logical_id,
                        suggestion="Ejecutar el renderer de operativa para este flujo",
                    )
                )

        # Cada flujo online → diálogo XML
        for dlg_entry in ctx.registry.all_of_type(ArtifactType.DIALOGO):
            dlg_path = ws / dlg_entry.relative_path
            if not dlg_path.is_file():
                issues.append(
                    _err(
                        "REPO-002",
                        f"Diálogo faltante para flujo online: "
                        f"{dlg_entry.relative_path}",
                        file=dlg_entry.relative_path,
                        artifact_id=dlg_entry.logical_id,
                        suggestion="Ejecutar el renderer de diálogo para este flujo",
                    )
                )

        # Cada regla con xml_validation_id → archivo de validación XML
        for rule in bp.rules:
            if rule.xml_validation_id:
                val_entries = ctx.registry.all_of_type(ArtifactType.VALIDACION)
                val_entry = next(
                    (e for e in val_entries if e.logical_id == rule.xml_validation_id),
                    None,
                )
                if val_entry is None:
                    issues.append(
                        _err(
                            "REPO-003",
                            f"Regla {rule.id} referencia xml_validation_id="
                            f"{rule.xml_validation_id!r} no encontrado en el registro",
                            artifact_id=rule.id,
                            suggestion=(
                                "Registrar la validación en el blueprint "
                                "o corregir xml_validation_id"
                            ),
                        )
                    )
                else:
                    val_path = ws / val_entry.relative_path
                    if not val_path.is_file():
                        issues.append(
                            _err(
                                "REPO-003",
                                f"Validación XML faltante para regla {rule.id}: "
                                f"{val_entry.relative_path}",
                                file=val_entry.relative_path,
                                artifact_id=val_entry.logical_id,
                                suggestion="Renderizar la validación XML para esta regla",
                            )
                        )

        # mapeo-componentes.xml debe existir
        mapeo_path = ws / "03-repositorio" / "mapeo-componentes.xml"
        if not mapeo_path.is_file():
            issues.append(
                _err(
                    "REPO-004",
                    "mapeo-componentes.xml no encontrado en 03-repositorio/",
                    file="03-repositorio/mapeo-componentes.xml",
                    suggestion="Ejecutar Phase5Service.run() para generar mapeo-componentes.xml",
                )
            )

        return issues
