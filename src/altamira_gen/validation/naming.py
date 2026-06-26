"""NamingValidator: verifica convenciones de nomenclatura de artefactos Altamira."""

import re

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

# Código de módulo: 3 chars A-Z0-9
_MODULE_CODE = re.compile(r"^[A-Z0-9]{3}$")

# Nombres físicos Altamira AR{TIPO}{MOD}{NNN} — 9 caracteres
#   AR + 1 tipo (P/C/R/J/M) + 3 módulo (A-Z0-9) + 3 secuencia (0-9)
_ALTAMIRA_CODE_NAME = re.compile(r"^AR[PCRJM][A-Z0-9]{3}[0-9]{3}$")

# DCLGEN: ARD{MOD}{NNN}
_ALTAMIRA_DCLGEN_NAME = re.compile(r"^ARD[A-Z0-9]{3}[0-9]{3}$")

# Tabla DB2: 1-18 chars A-Z0-9#@$_
_DB2_TABLE_NAME = re.compile(r"^[A-Z0-9#@$_]{1,18}$")

_ALTAMIRA_CODE_TYPES = {
    ArtifactType.PROGRAM,
    ArtifactType.COPYBOOK,
    ArtifactType.JOB,
    ArtifactType.PROC,
    ArtifactType.BMS,
}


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
            name = entry.physical_name.upper()

            if entry.artifact_type in _ALTAMIRA_CODE_TYPES:
                if not _ALTAMIRA_CODE_NAME.match(name):
                    issues.append(
                        _issue(
                            "NAME-002",
                            f"Nombre físico inválido para {entry.artifact_type.value}: "
                            f"{entry.physical_name!r} "
                            "(debe ser AR[PCRJM]{MOD3}{NNN3}, e.g. ARPPRE001)",
                            artifact_id=entry.logical_id,
                            suggestion="Usar PhysicalNameAllocator para generar nombres válidos",
                        )
                    )
            elif entry.artifact_type == ArtifactType.DCLGEN:
                if not _ALTAMIRA_DCLGEN_NAME.match(name):
                    issues.append(
                        _issue(
                            "NAME-002",
                            f"Nombre DCLGEN inválido: {entry.physical_name!r} "
                            "(debe ser ARD{MOD3}{NNN3}, e.g. ARDPRE001)",
                            artifact_id=entry.logical_id,
                            suggestion="DCLGEN es auto-generado por el ArtifactRegistry",
                        )
                    )
            elif entry.artifact_type == ArtifactType.TABLE:
                if not _DB2_TABLE_NAME.match(name):
                    issues.append(
                        _issue(
                            "NAME-003",
                            f"Nombre de tabla DB2 inválido: {entry.physical_name!r} "
                            "(debe ser 1-18 chars A-Z0-9#@$_)",
                            artifact_id=entry.logical_id,
                            suggestion="Corregir el nombre de tabla en el blueprint",
                        )
                    )

        return issues
