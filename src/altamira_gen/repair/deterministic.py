"""Reparaciones determinísticas: formato, referencias rotas, estructura."""

import logging
import re
from pathlib import Path

from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import (
    RepairAction,
    ValidationIssue,
    ValidationReport,
)

log = logging.getLogger(__name__)

_PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}")

# Issues que se pueden reparar determinísticamente
_DETERMINISTIC_CODES = frozenset(
    {
        "STRUCT-001",  # Directorio faltante
        "COBOL-001",  # Línea > 72 cols
        "COBOL-003",  # TAB en COBOL
        "COBOL-004",  # Placeholder sin renderizar
        "XML-003",    # Placeholder en XML
    }
)


def plan_deterministic_repairs(report: ValidationReport) -> list[RepairAction]:
    """Produce la lista de RepairActions para los issues reparables determinísticamente."""
    seen: set[tuple[str, str | None]] = set()
    actions: list[RepairAction] = []

    for issue in report.errors():
        if issue.code not in _DETERMINISTIC_CODES:
            continue
        key = (issue.code, issue.file)
        if key in seen:
            continue
        seen.add(key)
        actions.append(
            RepairAction(
                issue_code=issue.code,
                artifact_id=issue.artifact_id,
                file=issue.file,
                description=_describe(issue),
                is_semantic=False,
            )
        )

    return actions


def _describe(issue: ValidationIssue) -> str:
    match issue.code:
        case "STRUCT-001":
            return f"Crear directorio: {issue.message}"
        case "COBOL-001":
            return f"Truncar líneas > 72 en: {issue.file}"
        case "COBOL-003":
            return f"Reemplazar TABs en: {issue.file}"
        case "COBOL-004" | "XML-003":
            return f"Eliminar placeholders en: {issue.file}"
        case _:
            return issue.message


def apply_deterministic_repairs(
    actions: list[RepairAction],
    workspace: Path,
    registry: ArtifactRegistry,
) -> list[str]:
    """Aplica las reparaciones y retorna la lista de archivos modificados."""
    modified: list[str] = []

    for action in actions:
        try:
            changed = _apply_one(action, workspace, registry)
            if changed:
                modified.extend(changed)
                log.info("Reparado [%s]: %s", action.issue_code, action.file or "workspace")
        except Exception as exc:
            log.warning(
                "Falló reparación [%s] en %s: %s",
                action.issue_code,
                action.file,
                exc,
            )

    return modified


def _apply_one(
    action: RepairAction,
    workspace: Path,
    registry: ArtifactRegistry,
) -> list[str]:
    match action.issue_code:
        case "STRUCT-001":
            return _fix_missing_dir(workspace)
        case "COBOL-001" | "COBOL-003" | "COBOL-004":
            return _fix_cobol_format(action, workspace)
        case "XML-003":
            return _fix_xml_placeholder(action, workspace)
        case _:
            return []


def _fix_missing_dir(workspace: Path) -> list[str]:
    """Crea los directorios requeridos que falten."""
    from altamira_gen.validation.structure import _REQUIRED_LAYERS

    created: list[str] = []
    for layer in _REQUIRED_LAYERS:
        layer_path = workspace / layer
        if not layer_path.is_dir():
            layer_path.mkdir(parents=True, exist_ok=True)
            created.append(layer)
    return created


def _fix_cobol_format(action: RepairAction, workspace: Path) -> list[str]:
    """Trunca líneas largas, reemplaza TABs y elimina placeholders en COBOL."""
    if not action.file:
        return []
    file_path = workspace / action.file
    if not file_path.is_file():
        return []

    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []

    fixed: list[str] = []
    changed = False

    for raw in lines:
        line = raw
        # TAB → espacios
        if "\t" in line:
            line = line.replace("\t", "        ")
            changed = True
        # Truncar a 72
        if len(line) > 72:
            line = line[:72]
            changed = True
        # Placeholders → espacios
        if _PLACEHOLDER_RE.search(line):
            line = _PLACEHOLDER_RE.sub(lambda m: " " * len(m.group()), line)
            changed = True
        fixed.append(line)

    if changed:
        file_path.write_text("\n".join(fixed), encoding="utf-8")
        return [action.file]

    return []


def _fix_xml_placeholder(action: RepairAction, workspace: Path) -> list[str]:
    """Elimina placeholders sin renderizar de archivos XML."""
    if not action.file:
        return []
    file_path = workspace / action.file
    if not file_path.is_file():
        return []

    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError:
        return []

    fixed = _PLACEHOLDER_RE.sub("", text)
    if fixed != text:
        file_path.write_text(fixed, encoding="utf-8")
        return [action.file]

    return []
