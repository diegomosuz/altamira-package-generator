"""Planner funcional principal — coordina LLM, validación, normalización y persistencia.

El blueprint es el contrato central del sistema: define exactamente cuántos sistemas,
programas, copybooks, jobs, procs, tablas y reglas existirán, con sus IDs lógicos y
nombres físicos preasignados. Ninguna etapa posterior puede inventar entidades fuera
del blueprint.

El LLM se usa exclusivamente para completar la semántica (descripciones, condiciones,
acciones, mensajes, fragmentos de pseudocódigo). Los IDs, nombres físicos y cantidades
los genera el código determinístico (``QuantityAllocator``, ``PhysicalNameAllocator``).
"""

import json
import uuid
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import (
    ComplexityLevel,
    GenerationRequest,
    IssueSeverity,
    QuantityAllocation,
)
from altamira_gen.llm.protocol import LLMProvider
from altamira_gen.planning.blueprint_normalizer import BlueprintNormalizer
from altamira_gen.planning.blueprint_validator import BlueprintValidator
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.errors import (
    BlueprintFileError,
    PlannerError,
    RepairExhaustedError,
)
from altamira_gen.planning.external_programs import load_external_program_names
from altamira_gen.planning.llm_schemas import PlannerResponse
from altamira_gen.planning.logical_ids import LogicalIds, generate_logical_ids
from altamira_gen.planning.prompt_loader import PromptLoader
from altamira_gen.planning.regulations import RegulatoryCatalog
from altamira_gen.planning.run_store import RunStore

_DEFAULT_RUNS_DIR = Path("runs")
_MAX_REPAIRS = 1


class FunctionalPlanner:
    """Genera o carga un PackageBlueprint para una solicitud de generación.

    Dos modos de operación:
    - ``create_blueprint``: llama al LLM con los IDs preasignados; valida y normaliza la
      respuesta; intenta hasta un ciclo de reparación si hay errores.
    - ``load_blueprint_from_file``: carga un JSON del disco y le asigna un nuevo run_id,
      sin invocar al LLM. Útil para reproducibilidad y pruebas.
    """

    def __init__(
        self,
        llm_provider: LLMProvider | None = None,
        config_dir: Path | None = None,
        prompt_dir: Path | None = None,
        runs_dir: Path | None = None,
        debug_persist_prompts: bool = False,
    ) -> None:
        self._llm = llm_provider
        self._prompt_loader = PromptLoader(prompt_dir)
        self._validator = BlueprintValidator()
        self._normalizer = BlueprintNormalizer()
        self._run_store = RunStore(runs_dir or _DEFAULT_RUNS_DIR)
        self._regulations = RegulatoryCatalog(config_dir)
        self._external_programs = load_external_program_names(config_dir)
        self._debug = debug_persist_prompts

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_blueprint(
        self,
        request: GenerationRequest,
        allocation: QuantityAllocation,
    ) -> PackageBlueprint:
        """Llama al LLM y produce un PackageBlueprint validado y normalizado."""
        if self._llm is None:
            raise PlannerError("Se requiere un LLMProvider para create_blueprint.")

        logical_ids = generate_logical_ids(allocation.counts)
        run_id = str(uuid.uuid4())
        run_dir = self._run_store.init_run(run_id, request, allocation, logical_ids)
        module_code = self._resolve_module_code(allocation)

        try:
            blueprint = self._plan_with_llm(
                request, allocation, logical_ids, run_id, module_code
            )
        except Exception as exc:
            self._run_store.save_metadata(
                run_dir, run_id, type(self._llm).__name__, "",
                "v1", "v1", "FAILED", str(exc),
            )
            raise

        self._run_store.save_blueprint(run_dir, blueprint)
        self._run_store.save_metadata(
            run_dir, run_id, type(self._llm).__name__, "",
            "v1", "v1", "COMPLETED",
        )
        return blueprint

    def load_blueprint_from_file(
        self,
        blueprint_path: Path,
        request: GenerationRequest,
        allocation: QuantityAllocation,
    ) -> PackageBlueprint:
        """Carga un blueprint existente sin invocar al LLM."""
        logical_ids = generate_logical_ids(allocation.counts)
        run_id = str(uuid.uuid4())
        run_dir = self._run_store.init_run(run_id, request, allocation, logical_ids)

        try:
            text = blueprint_path.read_text(encoding="utf-8")
        except Exception as exc:
            raise BlueprintFileError(str(blueprint_path), str(exc)) from exc

        try:
            blueprint = PackageBlueprint.model_validate_json(text)
        except Exception as exc:
            raise BlueprintFileError(str(blueprint_path), f"JSON inválido: {exc}") from exc

        blueprint = blueprint.model_copy(update={"run_id": run_id})
        self._run_store.save_blueprint(run_dir, blueprint)
        self._run_store.save_metadata(
            run_dir, run_id, "file", "N/A", "file", "file", "COMPLETED",
        )
        return blueprint

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _plan_with_llm(
        self,
        request: GenerationRequest,
        allocation: QuantityAllocation,
        logical_ids: LogicalIds,
        run_id: str,
        module_code: str,
    ) -> PackageBlueprint:
        assert self._llm is not None

        system_prompt = self._prompt_loader.load_system("planner")
        user_prompt = self._render_user_prompt(request, allocation, logical_ids, module_code)

        raw = self._llm.generate_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=PlannerResponse,
            temperature=0.0,
        )
        assert isinstance(raw, PlannerResponse)

        issues = self._validator.validate(
            raw, logical_ids, self._regulations, self._external_programs
        )
        errors = [i for i in issues if i.severity == IssueSeverity.ERROR]

        if errors:
            raw = self._repair(raw, logical_ids, errors)
            issues = self._validator.validate(
                raw, logical_ids, self._regulations, self._external_programs
            )
            errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
            if errors:
                raise RepairExhaustedError([i.message for i in errors])

        return self._normalizer.normalize(
            response=raw,
            allocation=allocation,
            logical_ids=logical_ids,
            run_id=run_id,
            unit_name=request.unit,
            module_code=module_code,
            complexity=ComplexityLevel(request.complexity),
        )

    def _repair(
        self,
        response: PlannerResponse,
        logical_ids: LogicalIds,
        errors: list,
    ) -> PlannerResponse:
        assert self._llm is not None

        repair_template = self._prompt_loader.load_repair("planner")
        issues_json = json.dumps(
            [{"code": e.code, "message": e.message} for e in errors], ensure_ascii=False
        )
        ids_summary = json.dumps({
            "systems": logical_ids.system_ids,
            "programs": logical_ids.all_program_ids,
            "rules": logical_ids.rule_ids,
            "tables": logical_ids.table_ids,
        }, ensure_ascii=False)
        regs_json = json.dumps(sorted(self._regulations.all_ids()), ensure_ascii=False)

        repair_prompt = repair_template.replace("{{ issues_json }}", issues_json)
        repair_prompt = repair_prompt.replace(
            "{{ current_response_json }}", response.model_dump_json()
        )
        repair_prompt = repair_prompt.replace("{{ logical_ids_summary }}", ids_summary)
        repair_prompt = repair_prompt.replace("{{ regulations_json }}", regs_json)

        repaired = self._llm.generate_json(
            system_prompt=self._prompt_loader.load_system("planner"),
            user_prompt=repair_prompt,
            response_model=PlannerResponse,
            temperature=0.0,
        )
        assert isinstance(repaired, PlannerResponse)
        return repaired

    def _render_user_prompt(
        self,
        request: GenerationRequest,
        allocation: QuantityAllocation,
        logical_ids: LogicalIds,
        module_code: str,
    ) -> str:
        repo = ComplexityProfileRepository()
        profile = repo.get(ComplexityLevel(request.complexity))
        systems_with_programs = list(
            zip(logical_ids.system_ids, logical_ids.programs_by_system)
        )
        context = {
            "unit_name": request.unit,
            "module_code": module_code,
            "complexity": request.complexity,
            "num_systems": allocation.counts.num_systems,
            "total_programs": allocation.counts.total_programs,
            "num_rules": allocation.counts.num_rules,
            "num_tables": allocation.counts.num_tables,
            "num_jobs": allocation.counts.num_jobs,
            "num_procs": allocation.counts.num_procs,
            "num_bms_maps": allocation.counts.num_bms_maps,
            "num_batch_flows": allocation.counts.num_batch_flows,
            "num_online_flows": allocation.counts.num_online_flows,
            "systems_with_programs": systems_with_programs,
            "rule_ids": logical_ids.rule_ids,
            "table_ids": logical_ids.table_ids,
            "job_ids": logical_ids.job_ids,
            "proc_ids": logical_ids.proc_ids,
            "bms_ids": logical_ids.bms_ids,
            "batch_flow_ids": logical_ids.batch_flow_ids,
            "online_flow_ids": logical_ids.online_flow_ids,
            "regulations": self._regulations.all_refs(),
            "external_programs": sorted(self._external_programs),
            "loc_range": profile.loc_per_program,
            "cyclomatic_range": profile.cyclomatic_per_program,
            "coupling_range": profile.coupling_per_program,
        }
        return self._prompt_loader.render_user("planner", context)

    @staticmethod
    def _resolve_module_code(allocation: QuantityAllocation) -> str:
        if allocation.names.systems:
            return allocation.names.systems[0][:3]
        return "GEN"
