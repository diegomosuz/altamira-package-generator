"""Capa de generación de artefactos Altamira."""

from altamira_gen.generation.render_coordinator import RenderCoordinator
from altamira_gen.generation.semantic_builder import SemanticBuildError, SemanticModelBuilder
from altamira_gen.generation.semantic_model import (
    LinkageVar,
    ParagraphSpec,
    ProgramSemanticModel,
    SqlStatement,
    WorkingStorageVar,
)

__all__ = [
    "LinkageVar",
    "ParagraphSpec",
    "ProgramSemanticModel",
    "RenderCoordinator",
    "SemanticBuildError",
    "SemanticModelBuilder",
    "SqlStatement",
    "WorkingStorageVar",
]
