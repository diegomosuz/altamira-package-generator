"""Renderer de chains Control-M para flujos batch."""

from pathlib import Path

from altamira_gen.domain.blueprint import BatchFlow
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.base import CONTROLM_ENV, render_xml_checked


def render_controlm(flow: BatchFlow, registry: ArtifactRegistry, output_path: Path) -> None:
    try:
        job_entry = registry.get(flow.job_id)
        job_physical_names = [job_entry.physical_name]
    except Exception:
        job_physical_names = [flow.job_id]

    tmpl = CONTROLM_ENV.get_template("chain.xml.j2")
    content = tmpl.render(flow=flow, job_physical_names=job_physical_names)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_xml_checked(content, output_path)
