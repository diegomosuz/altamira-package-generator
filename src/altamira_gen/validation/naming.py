"""NamingValidator: verifica convenciones de nomenclatura de artefactos."""

import re

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

# Nombre COBOL/JCL: 1-8 chars, A-Z0-9#@$-
_COBOL_NAME = re.compile(r"^[A-Z0-9#@$-]{1,8}$")
# Nombre DB2 tabla: 1-18 chars
_DB2_TABLE_NAME = re.compile(r"^[A-Z0-9#@$_]{1,18}$")
# Código de módulo: 3 chars A-Z0-9
_MODULE_CODE = re.compile(r"^[A-Z0-9]{3}$")


def _issue(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    artifact_id: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.NAMING,
        message=msg,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


_COBOL_TYPES = {
    ArtifactType.PROGRAM,
    ArtifactType.COPYBOOK,
    ArtifactType.DCLGEN,
    ArtifactType.JOB,
    ArtifactType.PROC,
    ArtifactType.BMS,
}


class NamingValidator:
    """Verifica convenciones de nombres físicos para todos los artefactos."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        bp = ctx.blueprint

        # Código de módulo
        if not _MODULE_CODE.match(bp.module_code):
            issues.append(
                _issue(
                    "NAME-001",
                    f"Código de módulo inválido: {bp.module_code!r} "
                    "(debe ser 3 caracteres A-Z0-9)",
                    suggestion="Usar --module-code con 3 caracteres alfanuméricos en mayúsculas",
                )
            )

        for entry in ctx.registry.all_entries():
            if entry.is_external:
                continue
            name = entry.physical_name
            if entry.artifact_type in _COBOL_TYPES:
                if not _COBOL_NAME.match(name.upper()):
                    issues.append(
                        _issue(
                            "NAME-002",
                            f"Nombre físico inválido para {entry.artifact_type.value}: "
                            f"{name!r} (debe ser 1-8 chars A-Z0-9#@$-)",
                            artifact_id=entry.logical_id,
                            suggestion="Usar PhysicalNameAllocator para generar nombres válidos",
                        )
                    )
            elif entry.artifact_type == ArtifactType.TABLE:
                if not _DB2_TABLE_NAME.match(name.upper()):
                    issues.append(
                        _issue(
                            "NAME-003",
                            f"Nombre de tabla DB2 inválido: {name!r} "
                            "(debe ser 1-18 chars A-Z0-9#@$_)",
                            artifact_id=entry.logical_id,
                            suggestion="Corregir el nombre de tabla en el blueprint",
                        )
                    )

        return issues
