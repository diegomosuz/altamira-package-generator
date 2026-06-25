"""Renderer de mapas BMS."""

from pathlib import Path

from altamira_gen.domain.blueprint import BmsDefinition
from altamira_gen.renderers.base import BMS_ENV


def render_bms(bms: BmsDefinition, output_path: Path) -> None:
    tmpl = BMS_ENV.get_template("map.bms.j2")
    content = tmpl.render(bms=bms)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
