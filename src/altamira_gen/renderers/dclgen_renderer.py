"""Renderer de DCLGENs DB2."""

from pathlib import Path

from altamira_gen.domain.blueprint import TableDefinition
from altamira_gen.renderers.base import DCLGEN_ENV, _enforce_72


def render_dclgen(tbl: TableDefinition, output_path: Path) -> None:
    tmpl = DCLGEN_ENV.get_template("dclgen.cpy.j2")
    # El nombre físico del DCLGEN viene del output_path (ARD{MOD}{NNN})
    dname = output_path.stem
    content = tmpl.render(tbl=tbl, dclgen_name=dname)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_enforce_72(content), encoding="utf-8")
