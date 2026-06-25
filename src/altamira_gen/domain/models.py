"""Modelos de dominio principales de Altamira Gen."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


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
