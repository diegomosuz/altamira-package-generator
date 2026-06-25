"""JclProcValidator: verifica JCL y PROCs."""

import re

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

# PGM=NOMBRE en JCL
_JCL_PGM = re.compile(r"\bPGM=([A-Z0-9#@$-]{1,8})\b", re.IGNORECASE)
# EXEC PROC o EXEC nombre (sin PGM=)
_JCL_EXEC = re.compile(r"//\s*\S+\s+EXEC\s+([A-Z0-9#@$-]{1,8})\b", re.IGNORECASE)
# PROC dentro de INCLUDE o referenciado
_JCL_PROC_REF = re.compile(r"\bINCLUDE\s+MEMBER=([A-Z0-9#@$-]{1,8})\b", re.IGNORECASE)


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
        category=ValidationCategory.JCL,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class JclProcValidator:
    """Verifica que los JCL referencien programas y PROCs existentes."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        program_names: set[str] = {
            e.physical_name.upper() for e in ctx.registry.all_programs()
        }
        external_names: set[str] = {
            e.physical_name.upper()
            for e in ctx.registry.all_of_type(ArtifactType.EXTERNAL)
        }
        known_programs = program_names | external_names

        proc_names: set[str] = {
            e.physical_name.upper()
            for e in ctx.registry.all_of_type(ArtifactType.PROC)
        }

        for entry in ctx.registry.all_jobs():
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue
            rel = entry.relative_path
            try:
                text = file_path.read_text(encoding="utf-8")
            except OSError:
                continue

            for m in _JCL_PGM.finditer(text):
                pgm = m.group(1).upper()
                if pgm not in known_programs:
                    issues.append(
                        _err(
                            "JCL-001",
                            f"JCL {rel}: PGM={pgm!r} no es un programa registrado",
                            file=rel,
                            artifact_id=entry.logical_id,
                            suggestion=(
                                "Registrar el programa en el blueprint "
                                "o declarar como ExternalDependency"
                            ),
                        )
                    )

            for m in _JCL_PROC_REF.finditer(text):
                proc = m.group(1).upper()
                if proc not in proc_names:
                    issues.append(
                        _err(
                            "JCL-002",
                            f"JCL {rel}: PROC {proc!r} no está en el registro",
                            file=rel,
                            artifact_id=entry.logical_id,
                            suggestion="Agregar la definición del PROC al blueprint",
                        )
                    )

        # Verificar que los PROCs tengan su archivo
        for entry in ctx.registry.all_of_type(ArtifactType.PROC):
            proc_path = ws / entry.relative_path
            if not proc_path.is_file():
                issues.append(
                    _err(
                        "JCL-003",
                        f"Archivo PROC faltante: {entry.relative_path}",
                        severity=ValidationSeverity.WARNING,
                        file=entry.relative_path,
                        artifact_id=entry.logical_id,
                        suggestion="Renderizar el PROC desde la plantilla JCL",
                    )
                )

        return issues
