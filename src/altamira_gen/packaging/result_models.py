"""Modelos Pydantic para result.json del paquete generado."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from altamira_gen.domain.models import ComplexityLevel


class LayerInventory(BaseModel):
    """Inventario de archivos por capa del ZIP."""

    name: str
    file_count: int = Field(ge=0)
    total_bytes: int = Field(ge=0)


class WorkspaceInventory(BaseModel):
    """Inventario completo del workspace antes del empaquetado."""

    layers: list[LayerInventory] = Field(default_factory=list)
    total_files: int = Field(ge=0)
    total_bytes: int = Field(ge=0)
    unregistered_files: list[str] = Field(default_factory=list)
    missing_registered_files: list[str] = Field(default_factory=list)


class PackageInfo(BaseModel):
    """Información del archivo ZIP generado."""

    nombre: str
    ruta: str
    sha256: str
    tamanio_bytes: int = Field(ge=0)


class PackageMetricsSummary(BaseModel):
    """Resumen de métricas calculadas para incluir en result.json."""

    total_business_loc: int = Field(ge=0)
    median_cyclomatic: float = Field(ge=0.0)
    total_coupling: int = Field(ge=0)
    total_programs: int = Field(ge=0)
    complexity_requested: ComplexityLevel
    complexity_calculated: ComplexityLevel
    classification_matches: bool
    all_in_range: bool


class ValidationSummary(BaseModel):
    """Resumen del estado de validación para result.json."""

    error_count: int = Field(ge=0)
    warning_count: int = Field(ge=0)
    has_errors: bool
    can_package: bool
    cycles_run: int = Field(ge=0)


class GenerationResult(BaseModel):
    """Resultado completo de la generación del paquete Altamira."""

    run_id: str
    paquete: PackageInfo
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    complexity: ComplexityLevel
    unit_name: str
    module_code: str
    seed: int
    metrics: PackageMetricsSummary
    inventory: WorkspaceInventory
    validation: ValidationSummary
