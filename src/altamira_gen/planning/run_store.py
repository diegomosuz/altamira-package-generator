"""Persistencia de ejecuciones en el directorio runs/<run_id>/."""

import json
from datetime import UTC, datetime
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import GenerationRequest, QuantityAllocation
from altamira_gen.planning.logical_ids import LogicalIds


class RunStore:
    """Persiste los artefactos de una ejecución bajo runs/<run_id>/."""

    def __init__(self, runs_dir: Path) -> None:
        self._runs_dir = runs_dir

    def init_run(
        self,
        run_id: str,
        request: GenerationRequest,
        allocation: QuantityAllocation,
        logical_ids: LogicalIds,
    ) -> Path:
        """Crea el directorio del run y guarda los archivos iniciales."""
        run_dir = self._runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        (run_dir / "request.json").write_text(
            request.model_dump_json(indent=2), encoding="utf-8"
        )
        (run_dir / "allocation.json").write_text(
            allocation.model_dump_json(indent=2), encoding="utf-8"
        )

        planner_input = {
            "unit_name": request.unit,
            "complexity": request.complexity,
            "provider": request.provider,
            "seed": request.seed,
            "logical_ids_summary": {
                "systems": logical_ids.system_ids,
                "total_programs": len(logical_ids.all_program_ids),
                "total_rules": len(logical_ids.rule_ids),
                "total_tables": len(logical_ids.table_ids),
            },
        }
        (run_dir / "planner-input.json").write_text(
            json.dumps(planner_input, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        return run_dir

    def save_blueprint(self, run_dir: Path, blueprint: PackageBlueprint) -> None:
        """Guarda el blueprint normalizado en blueprint.json."""
        (run_dir / "blueprint.json").write_text(
            blueprint.model_dump_json(indent=2), encoding="utf-8"
        )

    def save_metadata(
        self,
        run_dir: Path,
        run_id: str,
        provider_name: str,
        model_name: str,
        system_prompt_version: str,
        user_prompt_version: str,
        status: str,
        error: str | None = None,
    ) -> None:
        """Guarda run-metadata.json sin secretos ni credenciales."""
        metadata: dict[str, object] = {
            "run_id": run_id,
            "status": status,
            "provider": provider_name,
            "model": model_name,
            "prompt_versions": {
                "system": system_prompt_version,
                "user": user_prompt_version,
            },
            "completed_at": datetime.now(UTC).isoformat(),
        }
        if error is not None:
            metadata["error"] = error
        (run_dir / "run-metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def load_blueprint(self, run_dir: Path) -> PackageBlueprint:
        """Carga el blueprint desde blueprint.json del directorio del run."""
        data = (run_dir / "blueprint.json").read_text(encoding="utf-8")
        return PackageBlueprint.model_validate_json(data)

    def get_run_dir(self, run_id: str) -> Path:
        return self._runs_dir / run_id
