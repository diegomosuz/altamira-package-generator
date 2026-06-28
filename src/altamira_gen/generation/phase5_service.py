"""Servicio de orquestación Fase 5: blueprint → workspace de artefactos.

Construye el workspace completo a partir del blueprint y un modelo semántico,
produciendo COBOL, copybooks, JCL, PROC, BMS, DDL, CSV y XML en las cuatro capas
del paquete (01-codigo, 02-parametria, 03-repositorio, 04-batch).

Modo de operación:
- ``fixture_dir=None``: generación determinística pura. RenderCoordinator construye
  modelos semánticos mínimos sin invocar al LLM. Usado en smoke-tests y cuando se
  proporciona ``--provider openai`` sin ``--semantic-fixtures``.
- ``fixture_dir=<path>``: carga los modelos semánticos desde archivos JSON del directorio.
  Cada archivo ``PGM-NNN.json`` corresponde a un programa del blueprint. Usado en
  generación determinística con fixtures de prueba.
"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from altamira_gen._paths import TEMPLATES_DIR
from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.generation.render_coordinator import RenderCoordinator
from altamira_gen.generation.semantic_model import ProgramSemanticModel
from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.registry.artifact_registry import ArtifactRegistry

log = logging.getLogger(__name__)

_TEMPLATES_ROOT = TEMPLATES_DIR


class Phase5Error(Exception):
    """Error de validación o renderizado en Fase 5."""


@dataclass
class Phase5Result:
    workspace: Path
    artifact_counts: dict[str, int] = field(default_factory=dict)
    semantic_models_loaded: int = 0
    total_artifacts: int = 0
    built_models: dict[str, ProgramSemanticModel] = field(default_factory=dict)


class Phase5Service:
    """Orquesta blueprint → workspace: registry, modelos semánticos, render, inventario.

    El ``ArtifactRegistry`` creado aquí es la única fuente de verdad para nombres físicos
    durante toda la Fase 5. Ningún renderer puede referenciar nombres fuera del registro.
    """

    def __init__(
        self,
        blueprint: PackageBlueprint,
        run_dir: Path,
        fixture_dir: Path | None = None,
        seed: int = 0,
        workspace_dir: Path | None = None,
    ) -> None:
        self._bp = blueprint
        self._run_dir = run_dir
        self._fixture_dir = fixture_dir
        self._seed = seed
        self._workspace = workspace_dir if workspace_dir is not None else run_dir / "workspace"

    @property
    def workspace(self) -> Path:
        return self._workspace

    def run(self) -> Phase5Result:
        # 1. Registry
        registry = ArtifactRegistry(self._bp)
        log.info("Registry construido: %d entradas", len(registry))

        # 2. Validar completitud de fixtures cuando se proporcionan
        if self._fixture_dir is not None:
            self._validate_fixtures(registry)

        # 3. Render de todos los artefactos
        coord = RenderCoordinator(
            blueprint=self._bp,
            workspace=self._workspace,
            fixture_dir=self._fixture_dir,
            seed=self._seed,
        )
        coord.render_all()
        log.info("Artefactos renderizados en %s", self._workspace)

        # 4. mapeo-componentes.xml en 03-repositorio/
        self._write_mapeo(registry)

        # 5. Inventario en run_dir/registry.json
        counts = self._count_by_type(registry)
        self._write_inventory(registry, counts)

        num_programs = len(registry.all_programs())
        total = sum(counts.values())

        return Phase5Result(
            workspace=self._workspace,
            artifact_counts=counts,
            semantic_models_loaded=num_programs,
            total_artifacts=total,
            built_models=coord.built_models,
        )

    # ------------------------------------------------------------------
    # Validación de fixtures
    # ------------------------------------------------------------------

    def _validate_fixtures(self, registry: ArtifactRegistry) -> None:
        assert self._fixture_dir is not None
        programs = registry.all_programs()
        program_ids = {e.logical_id for e in programs}

        for pgm_entry in programs:
            fixture_path = self._fixture_dir / f"{pgm_entry.logical_id}.json"
            if not fixture_path.exists():
                raise Phase5Error(
                    f"Fixture semántico faltante para {pgm_entry.logical_id!r} "
                    f"({pgm_entry.physical_name}): se esperaba {fixture_path}"
                )

        for json_file in self._fixture_dir.glob("*.json"):
            if json_file.stem not in program_ids:
                raise Phase5Error(
                    f"Fixture {json_file.name!r} no corresponde a ningún programa "
                    f"del blueprint. IDs válidos: {sorted(program_ids)}"
                )

    # ------------------------------------------------------------------
    # Mapeo de componentes
    # ------------------------------------------------------------------

    def _write_mapeo(self, registry: ArtifactRegistry) -> None:
        env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_ROOT / "xml")),
            undefined=StrictUndefined,
            keep_trailing_newline=True,
        )
        tmpl = env.get_template("mapeo-componentes.xml.j2")
        internal_entries = [e for e in registry.all_entries() if not e.is_external]
        content = tmpl.render(
            run_id=self._bp.run_id,
            blueprint_id=self._bp.id,
            unit_name=self._bp.unit_name,
            module_code=self._bp.module_code,
            complexity=self._bp.complexity.value,
            entries=sorted(internal_entries, key=lambda e: (e.artifact_type.value, e.logical_id)),
        )
        try:
            ET.fromstring(content)
        except ET.ParseError as exc:
            raise Phase5Error(f"mapeo-componentes.xml mal formado: {exc}") from exc

        mapeo_path = self._workspace / "03-repositorio" / "mapeo-componentes.xml"
        mapeo_path.parent.mkdir(parents=True, exist_ok=True)
        mapeo_path.write_text(content, encoding="utf-8")
        log.debug("mapeo-componentes.xml escrito: %s", mapeo_path)

    # ------------------------------------------------------------------
    # Inventario
    # ------------------------------------------------------------------

    def _count_by_type(self, registry: ArtifactRegistry) -> dict[str, int]:
        counts: dict[str, int] = {}
        for art_type in ArtifactType:
            n = len(registry.all_of_type(art_type))
            if n > 0:
                counts[art_type.value] = n
        return counts

    def _write_inventory(self, registry: ArtifactRegistry, counts: dict[str, int]) -> None:
        inventory = {
            "run_id": self._bp.run_id,
            "blueprint_id": self._bp.id,
            "workspace": str(self._workspace),
            "counts_by_type": counts,
            "artifacts": [
                {
                    "logical_id": e.logical_id,
                    "type": e.artifact_type.value,
                    "physical_name": e.physical_name,
                    "relative_path": e.relative_path,
                    "system_id": e.system_id,
                }
                for e in sorted(
                    (e for e in registry.all_entries() if not e.is_external),
                    key=lambda e: (e.artifact_type.value, e.logical_id),
                )
            ],
        }
        self._run_dir.mkdir(parents=True, exist_ok=True)
        (self._run_dir / "registry.json").write_text(
            json.dumps(inventory, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        log.debug("registry.json escrito en %s", self._run_dir)
