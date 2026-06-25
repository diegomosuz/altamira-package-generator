"""Renderer de artefactos XML: validaciones, operativas, diálogos."""

from pathlib import Path

from altamira_gen.domain.blueprint import BusinessRule, OnlineFlow
from altamira_gen.renderers.base import XML_ENV, render_xml_checked


def render_validacion(rule: BusinessRule, val_id: str, output_path: Path) -> None:
    tmpl = XML_ENV.get_template("validacion.xml.j2")
    content = tmpl.render(rule=rule, val_id=val_id)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_xml_checked(content, output_path)


def render_operativa(flow: OnlineFlow, output_path: Path) -> None:
    tmpl = XML_ENV.get_template("operativa.xml.j2")
    content = tmpl.render(flow=flow)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_xml_checked(content, output_path)


def render_dialogo(flow: OnlineFlow, output_path: Path) -> None:
    tmpl = XML_ENV.get_template("dialogo.xml.j2")
    content = tmpl.render(flow=flow)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_xml_checked(content, output_path)
