"""Modelos de métricas calculadas desde artefactos COBOL reales."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from altamira_gen.domain.models import ComplexityLevel


class MetricStatus(StrEnum):
    BELOW = "BELOW"
    IN_RANGE = "IN_RANGE"
    ABOVE = "ABOVE"


class MetricDeviation(BaseModel):
    """Desviación de una métrica respecto al rango objetivo del perfil."""

    metric: str = Field(description="loc | cyclomatic | coupling")
    program_id: str
    physical_name: str
    actual: int = Field(ge=0)
    target_min: int = Field(ge=0)
    target_max: int = Field(ge=0)
    status: MetricStatus


class ProgramMetrics(BaseModel):
    """Métricas calculadas para un programa COBOL individual."""

    program_id: str
    physical_name: str
    physical_loc: int = Field(ge=0)
    logical_loc: int = Field(ge=0)
    business_loc: int = Field(ge=0)
    cyclomatic: int = Field(ge=1)
    coupling: int = Field(ge=0)
    target_loc_min: int = Field(ge=0)
    target_loc_max: int = Field(ge=0)
    target_cyclomatic_min: int = Field(ge=1)
    target_cyclomatic_max: int = Field(ge=1)
    target_coupling_min: int = Field(ge=0)
    target_coupling_max: int = Field(ge=0)
    loc_status: MetricStatus
    cyclomatic_status: MetricStatus
    coupling_status: MetricStatus


class SystemMetrics(BaseModel):
    """Métricas agregadas de un sistema (grupo de programas)."""

    system_id: str
    programs: list[ProgramMetrics]
    median_loc: float = Field(ge=0.0)
    median_cyclomatic: float = Field(ge=0.0)
    median_coupling: float = Field(ge=0.0)
    complexity: ComplexityLevel


class PackageMetrics(BaseModel):
    """Métricas del paquete completo con clasificación y desviaciones."""

    blueprint_id: str
    run_id: str
    complexity_requested: ComplexityLevel
    systems: list[SystemMetrics]
    total_programs: int = Field(ge=0)
    total_business_loc: int = Field(ge=0)
    median_loc: float = Field(ge=0.0)
    median_cyclomatic: float = Field(ge=0.0)
    total_coupling: int = Field(ge=0)
    package_score: float = Field(ge=0.0)
    package_classification: ComplexityLevel
    deviations: list[MetricDeviation]
    all_in_range: bool
    iteration: int = Field(ge=0)
    computed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def all_programs(self) -> list[ProgramMetrics]:
        """Retorna todos los programas del paquete aplanados."""
        return [pm for sys in self.systems for pm in sys.programs]
