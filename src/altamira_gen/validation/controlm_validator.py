"""ControlMValidator: verifica que cada flujo batch tenga su archivo Control-M."""

import re
from xml.etree import ElementTree as ET

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

_CTM_JOB_REF = re.compile(r'\bJOBNAME\s*=\s*["\']?([A-Z0-9#@$-]{1,9})["\']?', re.IGNORECASE)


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
        category=ValidationCategory.CONTROLM,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class ControlMValidator:
    """Verifica que cada flujo batch tenga su cadena Control-M y sea válida."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        job_names: set[str] = {
            e.physical_name.upper() for e in ctx.registry.all_jobs()
        }

        for entry in ctx.registry.all_of_type(ArtifactType.CONTROLM):
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                issues.append(
                    _err(
                        "CTM-001",
                        f"Archivo Control-M faltante: {entry.relative_path}",
                        file=entry.relative_path,
                        artifact_id=entry.logical_id,
                        suggestion="Ejecutar el renderer de Control-M para este flujo",
                    )
                )
                continue

            rel = entry.relative_path
            try:
                text = file_path.read_text(encoding="utf-8")
                ET.fromstring(text)  # XML bien formado
            except ET.ParseError as exc:
                issues.append(
                    _err(
                        "CTM-002",
                        f"Control-M XML mal formado: {rel} — {exc}",
                        file=rel,
                        artifact_id=entry.logical_id,
                        suggestion="Verificar el template de Control-M",
                    )
                )
                continue

            # Cada cadena debe referenciar al menos un job registrado
            referenced_jobs = {m.group(1).upper() for m in _CTM_JOB_REF.finditer(text)}
            if not referenced_jobs:
                issues.append(
                    _err(
                        "CTM-003",
                        f"Control-M {rel} no referencia ningún JOBNAME",
                        severity=ValidationSeverity.WARNING,
                        file=rel,
                        artifact_id=entry.logical_id,
                        suggestion="Verificar que el template incluya JOBNAME",
                    )
                )
            for job_name in referenced_jobs:
                if job_name not in job_names:
                    issues.append(
                        _err(
                            "CTM-004",
                            f"Control-M {rel}: JOBNAME={job_name!r} "
                            "no corresponde a ningún job registrado",
                            file=rel,
                            artifact_id=entry.logical_id,
                            suggestion=(
                                "Corregir la referencia al job en la cadena Control-M"
                            ),
                        )
                    )

        return issues
