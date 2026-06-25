"""XmlValidator: XML bien formado, UTF-8, sin XXE ni placeholders."""

import re
from pathlib import Path
from xml.etree import ElementTree as ET

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

_XXE_PATTERN = re.compile(r"<!ENTITY|<!DOCTYPE.*SYSTEM", re.IGNORECASE | re.DOTALL)
_PLACEHOLDER = re.compile(r"\{\{.*?\}\}")

_XML_TYPES = {
    ArtifactType.OPERATIVA,
    ArtifactType.DIALOGO,
    ArtifactType.VALIDACION,
    ArtifactType.CONTROLM,
}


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
        category=ValidationCategory.XML,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class XmlValidator:
    """Verifica que todos los archivos XML del workspace sean válidos y seguros."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        # Todos los artefactos XML en el registro
        xml_entries = [
            e
            for e in ctx.registry.all_entries()
            if not e.is_external and e.artifact_type in _XML_TYPES
        ]

        # Incluir mapeo-componentes.xml (no está en el registro tipado)
        extra_xmls: list[Path] = [ws / "03-repositorio" / "mapeo-componentes.xml"]

        for entry in xml_entries:
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue
            issues.extend(_validate_xml_file(file_path, entry.relative_path, entry.logical_id))

        for extra in extra_xmls:
            if extra.is_file():
                rel = extra.relative_to(ws).as_posix()
                issues.extend(_validate_xml_file(extra, rel, None))

        return issues


def _validate_xml_file(
    path: Path,
    rel: str,
    artifact_id: str | None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        issues.append(
            _err(
                "XML-000",
                f"No se pudo leer {rel}: {exc}",
                file=rel,
                artifact_id=artifact_id,
            )
        )
        return issues

    # XXE
    if _XXE_PATTERN.search(text):
        issues.append(
            _err(
                "XML-002",
                f"Patrón XXE detectado en {rel}",
                file=rel,
                artifact_id=artifact_id,
                suggestion="Eliminar <!ENTITY o SYSTEM del XML",
            )
        )

    # Placeholders sin renderizar
    if _PLACEHOLDER.search(text):
        issues.append(
            _err(
                "XML-003",
                f"Token de plantilla sin renderizar en {rel}",
                file=rel,
                artifact_id=artifact_id,
                suggestion="Verificar el template Jinja2 del renderer XML",
            )
        )

    # XML bien formado
    try:
        ET.fromstring(text)
    except ET.ParseError as exc:
        issues.append(
            _err(
                "XML-001",
                f"XML mal formado en {rel}: {exc}",
                file=rel,
                artifact_id=artifact_id,
                suggestion="Corregir la estructura XML o regenerar con el renderer",
            )
        )

    return issues
