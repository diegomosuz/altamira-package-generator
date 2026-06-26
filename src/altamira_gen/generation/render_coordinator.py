"""Coordinador de renderizado: blueprint → workspace con todos los artefactos."""

import logging
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.generation.semantic_builder import SemanticModelBuilder
from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.bms_renderer import render_bms
from altamira_gen.renderers.cobol_renderer import render_cobol
from altamira_gen.renderers.controlm_renderer import render_controlm
from altamira_gen.renderers.copybook_renderer import render_copybook
from altamira_gen.renderers.dclgen_renderer import render_dclgen
from altamira_gen.renderers.ddl_renderer import (
    render_ddl,
    render_snapshot,
    render_snapshot_metadata,
)
from altamira_gen.renderers.jcl_renderer import render_job, render_proc
from altamira_gen.renderers.xml_renderer import render_dialogo, render_operativa, render_validacion

log = logging.getLogger(__name__)

# Subdirectorios del workspace
_WS_DIRS = [
    "01-codigo/cobol",
    "01-codigo/copybooks",
    "01-codigo/jcl",
    "01-codigo/procs",
    "01-codigo/bms",
    "01-codigo/dclgen",
    "02-parametria/ddl",
    "02-parametria/snapshots",
    "02-parametria/metadata",
    "03-repositorio/operativas",
    "03-repositorio/dialogos",
    "03-repositorio/validaciones",
    "04-batch/controlm",
]


class RenderCoordinator:
    """Orquesta la generación completa del workspace de artefactos."""

    def __init__(
        self,
        blueprint: PackageBlueprint,
        workspace: Path,
        fixture_dir: Path | None = None,
        seed: int = 0,
    ) -> None:
        self._bp = blueprint
        self._ws = workspace
        self._seed = seed
        self._registry = ArtifactRegistry(blueprint)
        self._builder = SemanticModelBuilder(self._registry, fixture_dir)
        self._built_models: dict[str, ProgramSemanticModel] = {}

    @property
    def registry(self) -> ArtifactRegistry:
        return self._registry

    @property
    def built_models(self) -> "dict[str, ProgramSemanticModel]":
        """Modelos semánticos construidos durante render_all(), keyed por logical_id."""
        return dict(self._built_models)

    def render_all(self) -> None:
        """Genera todos los artefactos del blueprint en el workspace."""
        self._create_dirs()
        self._render_programs()
        self._render_copybooks()
        self._render_tables()
        self._render_jobs()
        self._render_procs()
        self._render_bms()
        self._render_validaciones()
        self._render_online_flows()
        self._render_batch_flows()
        log.info("Workspace generado: %s", self._ws)

    # ------------------------------------------------------------------
    # Subdirectory setup
    # ------------------------------------------------------------------

    def _create_dirs(self) -> None:
        for subdir in _WS_DIRS:
            (self._ws / subdir).mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Renderers individuales
    # ------------------------------------------------------------------

    def _render_programs(self) -> None:
        for pgm_entry in self._registry.all_programs():
            semantic = self._builder.build(pgm_entry.logical_id)
            self._built_models[pgm_entry.logical_id] = semantic
            out = self._ws / pgm_entry.relative_path
            render_cobol(semantic, out)
            log.debug("COBOL: %s", out.name)

    def _render_copybooks(self) -> None:
        for sys in self._bp.systems:
            for cb in sys.copybooks:
                entry = self._registry.get_copybook(cb.id)
                out = self._ws / entry.relative_path
                render_copybook(cb, out)
                log.debug("Copybook: %s", out.name)

    def _render_tables(self) -> None:
        for sys in self._bp.systems:
            for tbl in sys.tables:
                tbl_entry = self._registry.get_table(tbl.id)
                ddl_out = self._ws / tbl_entry.relative_path
                render_ddl(tbl, ddl_out)
                log.debug("DDL: %s", ddl_out.name)

                dclgen_entry = self._registry.dclgen_for_table(tbl.id)
                dclgen_out = self._ws / dclgen_entry.relative_path
                render_dclgen(tbl, dclgen_out)
                log.debug("DCLGEN: %s", dclgen_out.name)

                snap_out = self._ws / "02-parametria/snapshots" / f"{tbl.physical_name}.csv"
                render_snapshot(tbl, snap_out, seed=self._seed)
                log.debug("Snapshot: %s", snap_out.name)

                meta_out = self._ws / "02-parametria/metadata" / f"{tbl.physical_name}-META.xml"
                render_snapshot_metadata(tbl, meta_out)
                log.debug("Snapshot metadata: %s", meta_out.name)

    def _render_jobs(self) -> None:
        for job in self._bp.jobs:
            entry = self._registry.get(job.id)
            out = self._ws / entry.relative_path
            render_job(job, self._registry, out)
            log.debug("JCL: %s", out.name)

    def _render_procs(self) -> None:
        for proc in self._bp.procs:
            entry = self._registry.get(proc.id)
            out = self._ws / entry.relative_path
            render_proc(proc, out)
            log.debug("PROC: %s", out.name)

    def _render_bms(self) -> None:
        for bms in self._bp.bms_maps:
            entry = self._registry.get(bms.id)
            out = self._ws / entry.relative_path
            render_bms(bms, out)
            log.debug("BMS: %s", out.name)

    def _render_validaciones(self) -> None:
        for rule in self._bp.rules:
            val_id = self._registry.val_id_for_rule(rule.id)
            entry = self._registry.get(val_id)
            out = self._ws / entry.relative_path
            render_validacion(rule, val_id, out)
            log.debug("Validacion XML: %s", out.name)

    def _render_online_flows(self) -> None:
        for flow in self._bp.online_flows:
            ope_entry = self._registry.get(f"OPE-{flow.id}")
            render_operativa(flow, self._ws / ope_entry.relative_path)
            dlg_entry = self._registry.get(f"DLG-{flow.id}")
            render_dialogo(flow, self._ws / dlg_entry.relative_path)
            log.debug("Online flow: %s", flow.id)

    def _render_batch_flows(self) -> None:
        for flow in self._bp.batch_flows:
            ctm_entry = self._registry.get(f"CTM-{flow.id}")
            out = self._ws / ctm_entry.relative_path
            render_controlm(flow, self._registry, out)
            log.debug("Control-M: %s", out.name)
