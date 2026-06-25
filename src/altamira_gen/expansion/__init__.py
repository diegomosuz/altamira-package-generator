"""Módulo de expansión determinística de artefactos COBOL."""

from altamira_gen.expansion.coordinator import ExpansionCoordinator
from altamira_gen.expansion.coupling_expander import CouplingExpander
from altamira_gen.expansion.cyclomatic_expander import CyclomaticExpander
from altamira_gen.expansion.loc_expander import LocExpander

__all__ = [
    "ExpansionCoordinator",
    "CouplingExpander",
    "CyclomaticExpander",
    "LocExpander",
]
