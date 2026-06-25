"""Renderer de copybooks COBOL."""

from pathlib import Path

from altamira_gen.domain.blueprint import CopybookDefinition
from altamira_gen.renderers.base import COPYBOOK_ENV, _enforce_72


def render_copybook(cb: CopybookDefinition, output_path: Path) -> None:
    tmpl = COPYBOOK_ENV.get_template("copybook.cpy.j2")
    content = tmpl.render(cb=cb)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_enforce_72(content), encoding="utf-8")
