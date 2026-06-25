"""Renderer de DCLGENs DB2."""

from pathlib import Path

from altamira_gen.domain.blueprint import TableDefinition
from altamira_gen.registry.artifact_entry import dclgen_name
from altamira_gen.renderers.base import DCLGEN_ENV, _enforce_72


def render_dclgen(tbl: TableDefinition, output_path: Path) -> None:
    tmpl = DCLGEN_ENV.get_template("dclgen.cpy.j2")
    content = tmpl.render(tbl=tbl, dclgen_name=dclgen_name(tbl.physical_name))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_enforce_72(content), encoding="utf-8")
