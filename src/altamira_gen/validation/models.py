"""Modelos de resultado de validación y reparación."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.registry.artifact_registry import ArtifactRegistry


class ValidationSeverity(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"


class ValidationCategory(StrEnum):
    STRUCTURE = "STRUCTURE"
    NAMING = "NAMING"
    COBOL_FORMAT = "COBOL_FORMAT"
    COBOL_REFS = "COBOL_REFS"
    SQL = "SQL"
    DDL_SNAPSHOT = "DDL_SNAPSHOT"
    JCL = "JCL"
    CONTROLM = "CONTROLM"
    XML = "XML"
    REPOSITORY = "REPOSITORY"
    TRACEABILITY = "TRACEABILITY"
    METRICS = "METRICS"
    SECURITY = "SECURITY"


class ValidationIssue(BaseModel):
    """Issue individual producido por un validador."""

    code: str = Field(min_length=1, description="Código estable de error, ej. STRUCT-001.")
    severity: ValidationSeverity
    category: ValidationCategory
    message: str = Field(min_length=1)
    file: str | None = None
    artifact_id: str | None = None
    suggestion: str | None = None


class ValidationReport(BaseModel):
    """Reporte completo de validación para un ciclo."""

    run_id: str
    workspace: str
    issues: list[ValidationIssue] = Field(default_factory=list)
    has_errors: bool = False
    error_count: int = Field(ge=0, default=0)
    warning_count: int = Field(ge=0, default=0)
    cycle: int = Field(ge=0, default=0)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def from_issues(
        cls,
        run_id: str,
        workspace: str,
        issues: list[ValidationIssue],
        cycle: int = 0,
    ) -> "ValidationReport":
        errors = sum(1 for i in issues if i.severity == ValidationSeverity.ERROR)
        warnings = sum(1 for i in issues if i.severity == ValidationSeverity.WARNING)
        return cls(
            run_id=run_id,
            workspace=workspace,
            issues=issues,
            has_errors=errors > 0,
            error_count=errors,
            warning_count=warnings,
            cycle=cycle,
        )

    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == ValidationSeverity.ERROR]

    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == ValidationSeverity.WARNING]

    def errors_by_category(self, category: ValidationCategory) -> list[ValidationIssue]:
        return [
            i
            for i in self.issues
            if i.severity == ValidationSeverity.ERROR and i.category == category
        ]


class RepairAction(BaseModel):
    """Acción de reparación planificada para un issue."""

    issue_code: str
    artifact_id: str | None = None
    file: str | None = None
    description: str
    is_semantic: bool = False


class RepairResult(BaseModel):
    """Resultado de un ciclo de reparación."""

    cycle: int = Field(ge=1)
    actions_attempted: int = Field(ge=0, default=0)
    actions_applied: int = Field(ge=0, default=0)
    actions_failed: int = Field(ge=0, default=0)
    files_modified: list[str] = Field(default_factory=list)
    errors_remaining: int = Field(ge=0, default=0)
    completed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


@dataclass
class ValidationContext:
    """Contexto compartido entre todos los validadores."""

    workspace: Path
    run_dir: Path
    blueprint: PackageBlueprint
    registry: ArtifactRegistry
    metrics_path: Path | None = None
    extra: dict[str, object] = field(default_factory=dict)

    @property
    def run_id(self) -> str:
        return self.blueprint.run_id
