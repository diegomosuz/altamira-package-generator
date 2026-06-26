"""StructureValidator: verifica capas, subdirectorios y archivos registrados."""

import logging
from pathlib import Path

from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

log = logging.getLogger(__name__)

_REQUIRED_LAYERS = [
    "01-codigo/cobol",
    "01-codigo/copybooks",
    "01-codigo/dclgen",
    "01-codigo/jcl",
    "02-parametria/ddl",
    "03-repositorio",
    "04-batch/controlm",
]

_LAYER_FOR_TYPE: dict[ArtifactType, str] = {
    ArtifactType.PROGRAM: "01-codigo/cobol",
    ArtifactType.COPYBOOK: "01-codigo/copybooks",
    ArtifactType.DCLGEN: "01-codigo/dclgen",
    ArtifactType.JOB: "01-codigo/jcl",
    ArtifactType.PROC: "01-codigo/procs",
    ArtifactType.BMS: "01-codigo/bms",
    ArtifactType.TABLE: "02-parametria/ddl",
    ArtifactType.OPERATIVA: "03-repositorio/operativas",
    ArtifactType.DIALOGO: "03-repositorio/dialogos",
    ArtifactType.VALIDACION: "03-repositorio/validaciones",
    ArtifactType.CONTROLM: "04-batch/controlm",
}


def _issue(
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
        category=ValidationCategory.STRUCTURE,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


class StructureValidator:
    """Verifica que el workspace tenga las cuatro capas y los artefactos registrados."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        # 1. Capas requeridas
        for layer in _REQUIRED_LAYERS:
            layer_path = ws / layer
            if not layer_path.is_dir():
                issues.append(
                    _issue(
                        "STRUCT-001",
                        f"Directorio requerido ausente: {layer}",
                        suggestion=f"Crear {layer_path}",
                    )
                )

        # 2. Cada artefacto registrado tiene su archivo
        for entry in ctx.registry.all_entries():
            if entry.is_external:
                continue
            expected_path = ws / entry.relative_path
            if not expected_path.is_file():
                issues.append(
                    _issue(
                        "STRUCT-002",
                        f"Artefacto registrado sin archivo: {entry.relative_path}",
                        artifact_id=entry.logical_id,
                        file=entry.relative_path,
                        suggestion=(
                            f"Generar el artefacto {entry.logical_id} "
                            f"({entry.physical_name})"
                        ),
                    )
                )

        # 3. Archivo en la capa correcta
        for entry in ctx.registry.all_entries():
            if entry.is_external or entry.artifact_type == ArtifactType.TABLE:
                continue
            expected_layer = _LAYER_FOR_TYPE.get(entry.artifact_type)
            if expected_layer is None:
                continue
            rel = entry.relative_path
            if not rel.startswith(expected_layer):
                issues.append(
                    _issue(
                        "STRUCT-003",
                        f"Artefacto en capa incorrecta: {rel} "
                        f"(esperado bajo {expected_layer})",
                        artifact_id=entry.logical_id,
                        file=rel,
                    )
                )

        # 4. Archivos en el workspace no registrados (warning)
        registered_paths: set[str] = {
            e.relative_path
            for e in ctx.registry.all_entries()
            if not e.is_external
        }
        registered_paths.add("03-repositorio/mapeo-componentes.xml")
        # Snapshots CSV y sus metadatos XML no están en el ArtifactRegistry
        for sys_bp in ctx.blueprint.systems:
            for tbl in sys_bp.tables:
                registered_paths.add(
                    f"02-parametria/snapshots/{tbl.physical_name}.csv"
                )
                registered_paths.add(
                    f"02-parametria/metadata/{tbl.physical_name}-META.xml"
                )

        for file_path in _iter_files(ws):
            rel = file_path.relative_to(ws).as_posix()
            if rel not in registered_paths:
                issues.append(
                    _issue(
                        "STRUCT-004",
                        f"Archivo no registrado en el workspace: {rel}",
                        severity=ValidationSeverity.WARNING,
                        file=rel,
                        suggestion="Agregar al registro o eliminar el archivo",
                    )
                )

        return issues


def _iter_files(ws: Path) -> list[Path]:
    """Retorna todos los archivos bajo el workspace."""
    return [p for p in ws.rglob("*") if p.is_file()]
