"""Renderer de JCL y PROCs."""

from pathlib import Path

from altamira_gen.domain.blueprint import JobDefinition, ProcDefinition
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.base import JCL_ENV, PROC_ENV


def render_job(job: JobDefinition, registry: ArtifactRegistry, output_path: Path) -> None:
    step_program_names = []
    for pgm_id in job.step_program_ids:
        try:
            step_program_names.append(registry.get_program(pgm_id).physical_name)
        except Exception:
            step_program_names.append(pgm_id)
    tmpl = JCL_ENV.get_template("job.jcl.j2")
    content = tmpl.render(job=job, step_program_names=step_program_names)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")


def render_proc(proc: ProcDefinition, output_path: Path) -> None:
    tmpl = PROC_ENV.get_template("proc.proc.j2")
    content = tmpl.render(proc=proc)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
