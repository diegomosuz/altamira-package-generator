"""Renderer COBOL: ProgramSemanticModel → archivo .cbl con límite 72 cols."""

from pathlib import Path

from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.renderers.base import COBOL_ENV, _enforce_72


def render_cobol(pgm: ProgramSemanticModel, output_path: Path) -> None:
    """Renderiza un programa COBOL desde su modelo semántico."""
    tmpl = COBOL_ENV.get_template("program.cbl.j2")
    content = tmpl.render(pgm=pgm)
    enforced = _enforce_72(content)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(enforced, encoding="utf-8")
