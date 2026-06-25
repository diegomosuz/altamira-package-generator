"""Registro central de artefactos Altamira."""

from altamira_gen.registry.artifact_entry import ArtifactEntry, ArtifactType, dclgen_name, path_for
from altamira_gen.registry.artifact_registry import ArtifactRegistry, RegistryError

__all__ = [
    "ArtifactEntry",
    "ArtifactRegistry",
    "ArtifactType",
    "RegistryError",
    "dclgen_name",
    "path_for",
]
