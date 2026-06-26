"""Tipos y entradas del registro de artefactos."""

from enum import StrEnum

from pydantic import BaseModel, Field


class ArtifactType(StrEnum):
    PROGRAM = "PROGRAM"
    COPYBOOK = "COPYBOOK"
    DCLGEN = "DCLGEN"
    TABLE = "TABLE"
    JOB = "JOB"
    PROC = "PROC"
    BMS = "BMS"
    OPERATIVA = "OPERATIVA"
    DIALOGO = "DIALOGO"
    VALIDACION = "VALIDACION"
    CONTROLM = "CONTROLM"
    EXTERNAL = "EXTERNAL"


class ArtifactEntry(BaseModel):
    """Entrada en el registro de artefactos."""

    logical_id: str = Field(min_length=1)
    artifact_type: ArtifactType
    physical_name: str = Field(min_length=1)
    relative_path: str = Field(min_length=1)
    system_id: str | None = None
    is_external: bool = False
    outgoing: list[str] = Field(default_factory=list)
    incoming: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)


def path_for(artifact_type: ArtifactType, physical_name: str) -> str:
    """Devuelve la ruta relativa estándar para un tipo de artefacto."""
    match artifact_type:
        case ArtifactType.PROGRAM:
            return f"01-codigo/cobol/{physical_name}.cbl"
        case ArtifactType.COPYBOOK:
            return f"01-codigo/copybooks/{physical_name}.cpy"
        case ArtifactType.DCLGEN:
            return f"01-codigo/dclgen/{physical_name}.dclgen"
        case ArtifactType.JOB:
            return f"01-codigo/jcl/{physical_name}.jcl"
        case ArtifactType.PROC:
            return f"01-codigo/procs/{physical_name}.proc"
        case ArtifactType.BMS:
            return f"01-codigo/bms/{physical_name}.bms"
        case ArtifactType.TABLE:
            return f"02-parametria/ddl/{physical_name}.sql"
        case ArtifactType.OPERATIVA:
            return f"03-repositorio/operativas/{physical_name}.xml"
        case ArtifactType.DIALOGO:
            return f"03-repositorio/dialogos/{physical_name}.xml"
        case ArtifactType.VALIDACION:
            return f"03-repositorio/validaciones/{physical_name}.xml"
        case ArtifactType.CONTROLM:
            return f"04-batch/controlm/{physical_name}.xml"
        case ArtifactType.EXTERNAL:
            return f"_external/{physical_name}"
        case _:
            return f"_misc/{physical_name}"


def dclgen_name(table_physical: str) -> str:
    """Genera el nombre físico legado del DCLGEN a partir del nombre de tabla.

    Mantenida para compatibilidad; el ArtifactRegistry usa ARD{MOD}{NNN}.
    """
    return ("D" + table_physical)[:8]
