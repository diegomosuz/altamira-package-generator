"""CopyReferenceValidator y CallReferenceValidator."""

import re

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

_COPY_STMT = re.compile(r"\bCOPY\s+([A-Z0-9#@$-]{1,8})\b", re.IGNORECASE)
_CALL_LITERAL = re.compile(r"\bCALL\s+'([A-Z0-9#@$-]{1,30})'", re.IGNORECASE)


def _issue(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    category: ValidationCategory,
    file: str | None = None,
    artifact_id: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=category,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


def _read_content_lines(path_obj: object) -> list[str]:
    from pathlib import Path

    p = path_obj  # type: ignore[assignment]
    assert isinstance(p, Path)
    try:
        return p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def _cobol_content(line: str) -> str:
    """Extrae contenido de código (cols 8-72) de una línea COBOL."""
    if len(line) > 6 and line[6] in ("*", "/"):
        return ""
    return line[7:72] if len(line) > 7 else ""


class CopyReferenceValidator:
    """Verifica que cada COPY en COBOL referencie un copybook registrado."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        # Nombres de copybooks registrados (en mayúsculas)
        registered_copies: set[str] = {
            e.physical_name.upper()
            for e in ctx.registry.all_copybooks()
        }
        registered_dclgens: set[str] = {
            e.physical_name.upper()
            for e in ctx.registry.all_of_type(ArtifactType.DCLGEN)
        }
        all_known = registered_copies | registered_dclgens

        referenced: set[str] = set()

        for entry in ctx.registry.all_programs():
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue
            lines = _read_content_lines(file_path)
            for line in lines:
                content = _cobol_content(line)
                for m in _COPY_STMT.finditer(content):
                    target = m.group(1).upper()
                    referenced.add(target)
                    if target not in all_known:
                        issues.append(
                            _issue(
                                "COPY-001",
                                f"COPY '{target}' en {entry.relative_path} "
                                "no está en el registro",
                                category=ValidationCategory.COBOL_REFS,
                                file=entry.relative_path,
                                artifact_id=entry.logical_id,
                                suggestion=(
                                    "Registrar el copybook en el blueprint "
                                    "o corregir el nombre"
                                ),
                            )
                        )

        # Copybooks huérfanos (registrados pero nunca COPYados) — WARNING
        for cb in ctx.registry.all_copybooks():
            if cb.physical_name.upper() not in referenced:
                issues.append(
                    _issue(
                        "COPY-002",
                        f"Copybook {cb.physical_name!r} registrado pero nunca COPYado",
                        severity=ValidationSeverity.WARNING,
                        category=ValidationCategory.COBOL_REFS,
                        artifact_id=cb.logical_id,
                        suggestion="Incluir un COPY en algún programa o eliminar del blueprint",
                    )
                )

        return issues


class CallReferenceValidator:
    """Verifica que cada CALL 'X' referencie un programa interno o externo declarado."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        internal_names: set[str] = {
            e.physical_name.upper() for e in ctx.registry.all_programs()
        }
        external_names: set[str] = {
            e.physical_name.upper()
            for e in ctx.registry.all_of_type(ArtifactType.EXTERNAL)
        }
        known_names = internal_names | external_names

        for entry in ctx.registry.all_programs():
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue
            lines = _read_content_lines(file_path)
            for line in lines:
                content = _cobol_content(line)
                for m in _CALL_LITERAL.finditer(content):
                    target = m.group(1).upper()
                    if target not in known_names:
                        issues.append(
                            _issue(
                                "CALL-001",
                                f"CALL '{target}' en {entry.relative_path} "
                                "no referencia un programa conocido",
                                category=ValidationCategory.COBOL_REFS,
                                severity=ValidationSeverity.WARNING,
                                file=entry.relative_path,
                                artifact_id=entry.logical_id,
                                suggestion=(
                                    "Declarar como ExternalDependency en el blueprint "
                                    "o corregir el nombre"
                                ),
                            )
                        )

        return issues
