"""Protocolo común para todos los validadores."""

from typing import Protocol, runtime_checkable

from altamira_gen.validation.models import ValidationContext, ValidationIssue


@runtime_checkable
class PackageValidator(Protocol):
    """Interfaz que deben implementar todos los validadores."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        """Ejecuta las validaciones y retorna la lista de issues encontrados."""
        ...
