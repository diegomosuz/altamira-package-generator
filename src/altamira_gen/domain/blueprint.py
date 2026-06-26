"""Modelos del blueprint central de paquete Altamira."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from altamira_gen.domain.models import ArtifactCounts, ComplexityLevel, MetricTargets


class ProgramType(StrEnum):
    BATCH = "BATCH"
    ONLINE = "ONLINE"
    SUBROUTINE = "SUBROUTINE"


# ---------------------------------------------------------------------------
# Reglas de negocio
# ---------------------------------------------------------------------------


class RuleCondition(BaseModel):
    """Condición de una regla de negocio."""

    expression: str = Field(min_length=1)
    input_fields: list[str] = Field(default_factory=list)


class RuleAction(BaseModel):
    """Acción resultante de una regla de negocio."""

    description: str = Field(min_length=1)
    output_fields: list[str] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None


class BusinessRule(BaseModel):
    """Regla de negocio trazable desde COBOL hasta XML y tabla paramétrica."""

    id: str = Field(pattern=r"^RN-\d{3}$", description="ID estable RN-NNN.")
    name: str = Field(min_length=1)
    description: str = ""
    condition: RuleCondition
    action: RuleAction
    priority: int = Field(ge=1, le=999)
    input_data: list[str] = Field(default_factory=list)
    parameters: dict[str, str] = Field(default_factory=dict)
    regulation_id: str | None = None
    program_id: str | None = None
    paragraph: str | None = None
    xml_validation_id: str | None = None
    table_parameter_id: str | None = None
    test_cases: list[dict[str, str]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Artefactos de datos
# ---------------------------------------------------------------------------


class IndexDefinition(BaseModel):
    """Índice DB2."""

    name: str = Field(min_length=1, max_length=18)
    columns: list[str] = Field(min_length=1)
    unique: bool = False


class ColumnDefinition(BaseModel):
    """Columna de tabla DB2."""

    name: str = Field(min_length=1, max_length=30)
    db2_type: str = Field(min_length=1)
    length: int | None = Field(default=None, ge=1)
    precision: int | None = Field(default=None, ge=1)
    scale: int | None = Field(default=None, ge=0)
    nullable: bool = True
    primary_key: bool = False
    description: str = ""


class TableDefinition(BaseModel):
    """Tabla DB2 con columnas, claves e índices."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=18)
    schema_name: str = Field(default="DBOALT", min_length=1, max_length=8)
    description: str = ""
    columns: list[ColumnDefinition] = Field(default_factory=list)
    primary_keys: list[str] = Field(default_factory=list)
    indexes: list[IndexDefinition] = Field(default_factory=list)

    @property
    def qualified_name(self) -> str:
        return f"{self.schema_name}.{self.physical_name}"


class CopybookDefinition(BaseModel):
    """Copybook COBOL con su tipo lógico."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=9)
    description: str = ""
    copybook_type: str = Field(
        default="WORKING_STORAGE",
        description="WORKING_STORAGE | LINKAGE | FILE | DCLGEN",
    )


class ExternalDependency(BaseModel):
    """Dependencia externa declarada (programa, cola MQ, archivo VSAM)."""

    name: str = Field(min_length=1, max_length=44)
    dep_type: str = Field(description="PROGRAM | MQ_QUEUE | VSAM_FILE | DATASET")
    description: str = ""


# ---------------------------------------------------------------------------
# Artefactos JCL y CICS
# ---------------------------------------------------------------------------


class JobDefinition(BaseModel):
    """Job JCL."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=9)
    description: str = ""
    step_program_ids: list[str] = Field(default_factory=list)


class ProcDefinition(BaseModel):
    """PROC JCL reutilizable."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=9)
    description: str = ""
    parameters: list[str] = Field(default_factory=list)


class BmsDefinition(BaseModel):
    """Mapa BMS para transacciones CICS online."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=9)
    map_name: str = Field(min_length=1, max_length=9)
    description: str = ""
    transaction_id: str = Field(min_length=1, max_length=4)


# ---------------------------------------------------------------------------
# Flujos
# ---------------------------------------------------------------------------


class BatchFlow(BaseModel):
    """Flujo de procesamiento batch."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    job_id: str
    step_program_ids: list[str] = Field(default_factory=list)
    frequency: str = Field(default="DAILY", description="DAILY | MONTHLY | ON_DEMAND | WEEKLY")


class OnlineFlow(BaseModel):
    """Flujo de transacción CICS online."""

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    transaction_id: str = Field(min_length=1, max_length=4)
    bms_map_id: str | None = None
    dialog_program_id: str | None = None


# ---------------------------------------------------------------------------
# Blueprint de programa y sistema
# ---------------------------------------------------------------------------


class ProgramBlueprint(BaseModel):
    """Blueprint de un programa COBOL individual."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=9)
    program_type: ProgramType
    description: str = ""
    target_loc: int = Field(ge=0)
    target_cyclomatic: int = Field(ge=1)
    target_coupling: int = Field(ge=0)
    copybook_ids: list[str] = Field(default_factory=list)
    table_ids: list[str] = Field(default_factory=list)
    calls_internal: list[str] = Field(default_factory=list)
    calls_external: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)


class SystemBlueprint(BaseModel):
    """Blueprint de un sistema dentro del paquete."""

    id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=8)
    description: str = ""
    programs: list[ProgramBlueprint] = Field(default_factory=list)
    copybooks: list[CopybookDefinition] = Field(default_factory=list)
    tables: list[TableDefinition] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Blueprint del paquete completo
# ---------------------------------------------------------------------------


class PackageBlueprint(BaseModel):
    """Blueprint central: contrato completo del paquete Altamira a generar."""

    id: str = Field(min_length=1, description="Identificador único del blueprint (UUID).")
    run_id: str = Field(min_length=1, description="ID del run al que pertenece.")
    complexity: ComplexityLevel
    unit_name: str = Field(min_length=1)
    module_code: str = Field(pattern=r"^[A-Z0-9]{3}$")
    systems: list[SystemBlueprint] = Field(default_factory=list)
    jobs: list[JobDefinition] = Field(default_factory=list)
    procs: list[ProcDefinition] = Field(default_factory=list)
    bms_maps: list[BmsDefinition] = Field(default_factory=list)
    batch_flows: list[BatchFlow] = Field(default_factory=list)
    online_flows: list[OnlineFlow] = Field(default_factory=list)
    rules: list[BusinessRule] = Field(default_factory=list)
    external_dependencies: list[ExternalDependency] = Field(default_factory=list)
    counts: ArtifactCounts | None = None
    metric_targets: MetricTargets | None = None
    catalog_hashes: dict[str, str] = Field(default_factory=dict)
    blueprint_hash: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
