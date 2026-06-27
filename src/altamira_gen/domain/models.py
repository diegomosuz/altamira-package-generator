"""Modelos de dominio principales de Altamira Gen."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class ComplexityLevel(StrEnum):
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
    MUY_ALTA = "MUY_ALTA"


class GenerationStatus(StrEnum):
    REQUEST_VALIDATED = "REQUEST_VALIDATED"
    BLUEPRINT_CREATED = "BLUEPRINT_CREATED"
    BLUEPRINT_VALIDATED = "BLUEPRINT_VALIDATED"
    REGISTRY_BUILT = "REGISTRY_BUILT"
    ARTIFACTS_RENDERED = "ARTIFACTS_RENDERED"
    METRICS_CALCULATED = "METRICS_CALCULATED"
    PACKAGE_VALIDATED = "PACKAGE_VALIDATED"
    REPAIRED = "REPAIRED"
    MANIFEST_CREATED = "MANIFEST_CREATED"
    ZIP_CREATED = "ZIP_CREATED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class GenerationRequest(BaseModel):
    """Parámetros de una solicitud de generación de paquete Altamira."""

    complexity: ComplexityLevel
    unit: str = Field(min_length=1, description="Nombre de la unidad funcional bancaria.")
    provider: str = Field(default="openai", description="Proveedor LLM: openai o pwc_gateway.")
    seed: int | None = Field(
        default=None, description="Semilla para reproducibilidad determinística."
    )
    output_dir: str = Field(default="./output", description="Directorio de salida del paquete ZIP.")
    module_code: str | None = Field(
        default=None,
        pattern=r"^[A-Z0-9]{3}$",
        description=(
            "Código de módulo de 3 caracteres (A-Z0-9). "
            "Si no se provee, se deriva determinísticamente del nombre de la unidad."
        ),
    )


class GenerationResult(BaseModel):
    """Resultado completo de una ejecución de generación."""

    run_id: str = Field(description="Identificador único de la ejecución (UUID).")
    request: GenerationRequest
    status: GenerationStatus
    package_path: str | None = Field(default=None, description="Ruta absoluta al ZIP generado.")
    sha256: str | None = Field(default=None, description="Hash SHA-256 del ZIP final.")
    error: str | None = Field(default=None, description="Mensaje de error si el estado es FAILED.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Marca temporal de creación en UTC.",
    )


# ---------------------------------------------------------------------------
# Catálogo — unidad funcional y regulación
# ---------------------------------------------------------------------------


class FunctionalUnit(BaseModel):
    """Unidad funcional bancaria del catálogo unit_modules.yaml."""

    name: str = Field(min_length=1)
    module_code: str = Field(pattern=r"^[A-Z0-9]{3}$")
    description: str = ""
    domain: str = ""


class RegulationRef(BaseModel):
    """Referencia regulatoria del catálogo regulations_catalog.yaml."""

    id: str = Field(min_length=1)
    title: str
    authority: str
    jurisdiction: str = ""
    year: int | None = None
    description: str = ""


# ---------------------------------------------------------------------------
# Perfil de complejidad
# ---------------------------------------------------------------------------


class IntRange(BaseModel):
    """Rango entero inclusivo [min, max]."""

    min: int
    max: int

    @model_validator(mode="after")
    def validate_order(self) -> "IntRange":
        if self.min > self.max:
            raise ValueError(f"min ({self.min}) must be <= max ({self.max})")
        return self

    def contains(self, value: int) -> bool:
        return self.min <= value <= self.max

    def clamp(self, value: int) -> int:
        return max(self.min, min(self.max, value))


class ComplexityProfile(BaseModel):
    """Perfil de complejidad con rangos para todos los artefactos y métricas."""

    level: ComplexityLevel
    loc_system: IntRange
    coupling_component: IntRange
    package_score: IntRange
    rules: IntRange
    systems: IntRange
    programs_per_system: IntRange
    copybooks_per_system: IntRange
    programs_total: IntRange
    copybooks_total: IntRange
    tables: IntRange
    jobs: IntRange
    procs: IntRange
    bms_maps: IntRange
    online_flows: IntRange
    batch_flows: IntRange
    loc_per_program: IntRange
    cyclomatic_per_program: IntRange
    cyclomatic_system_max: int
    coupling_per_program: IntRange


# ---------------------------------------------------------------------------
# Cantidades y metas de métricas asignadas determinísticamente
# ---------------------------------------------------------------------------


class ArtifactCounts(BaseModel):
    """Cantidades exactas asignadas por el QuantityAllocator."""

    num_systems: int = Field(ge=1)
    programs_per_system: list[int]
    copybooks_per_system: list[int]
    num_tables: int = Field(ge=0)
    num_jobs: int = Field(ge=0)
    num_procs: int = Field(ge=0)
    num_bms_maps: int = Field(ge=0)
    num_online_flows: int = Field(ge=0)
    num_batch_flows: int = Field(ge=0)
    num_rules: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_system_lists(self) -> "ArtifactCounts":
        n = self.num_systems
        if len(self.programs_per_system) != n:
            raise ValueError(
                f"programs_per_system debe tener {n} elemento(s), "
                f"tiene {len(self.programs_per_system)}"
            )
        if len(self.copybooks_per_system) != n:
            raise ValueError(
                f"copybooks_per_system debe tener {n} elemento(s), "
                f"tiene {len(self.copybooks_per_system)}"
            )
        return self

    @property
    def total_programs(self) -> int:
        return sum(self.programs_per_system)

    @property
    def total_copybooks(self) -> int:
        return sum(self.copybooks_per_system)


class MetricTargets(BaseModel):
    """Metas de métricas por programa (objetivos para la fase de expansión)."""

    loc_by_program: list[int]
    cyclomatic_by_program: list[int]
    coupling_by_program: list[int]

    @model_validator(mode="after")
    def validate_lengths(self) -> "MetricTargets":
        n = len(self.loc_by_program)
        if len(self.cyclomatic_by_program) != n:
            raise ValueError("Todas las listas de métricas deben tener la misma longitud")
        if len(self.coupling_by_program) != n:
            raise ValueError("Todas las listas de métricas deben tener la misma longitud")
        return self

    @property
    def total_programs(self) -> int:
        return len(self.loc_by_program)


class AllocatedNames(BaseModel):
    """Nombres físicos asignados por el PhysicalNameAllocator."""

    systems: list[str]
    programs_by_system: list[list[str]]
    copybooks_by_system: list[list[str]]
    tables: list[str]
    jobs: list[str]
    procs: list[str]
    bms_maps: list[str]

    @model_validator(mode="after")
    def validate_system_consistency(self) -> "AllocatedNames":
        n = len(self.systems)
        if len(self.programs_by_system) != n:
            raise ValueError(
                f"programs_by_system debe tener {n} sublista(s), "
                f"tiene {len(self.programs_by_system)}"
            )
        if len(self.copybooks_by_system) != n:
            raise ValueError(
                f"copybooks_by_system debe tener {n} sublista(s), "
                f"tiene {len(self.copybooks_by_system)}"
            )
        return self

    @property
    def all_programs(self) -> list[str]:
        return [name for sys_progs in self.programs_by_system for name in sys_progs]

    @property
    def all_copybooks(self) -> list[str]:
        return [name for sys_copies in self.copybooks_by_system for name in sys_copies]


# ---------------------------------------------------------------------------
# Asignación completa (counts + targets + nombres)
# ---------------------------------------------------------------------------


class QuantityAllocation(BaseModel):
    """Resultado completo de la asignación determinística para un run."""

    counts: ArtifactCounts
    targets: MetricTargets
    names: AllocatedNames


# ---------------------------------------------------------------------------
# Problemas de validación
# ---------------------------------------------------------------------------


class IssueSeverity(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"


class ValidationIssue(BaseModel):
    """Problema detectado durante la validación de un blueprint o paquete."""

    code: str = Field(min_length=1)
    severity: IssueSeverity
    field: str | None = None
    message: str = Field(min_length=1)
    component: str | None = None
