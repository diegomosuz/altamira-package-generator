"""Pruebas unitarias del FunctionalPlanner."""

import json
from pathlib import Path

import pytest

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.domain.models import (
    AllocatedNames,
    ArtifactCounts,
    ComplexityLevel,
    GenerationRequest,
    MetricTargets,
    QuantityAllocation,
)
from altamira_gen.llm.exceptions import LLMError
from altamira_gen.llm.fake_provider import FakeLLMProvider
from altamira_gen.planning.errors import BlueprintFileError, PlannerError, RepairExhaustedError
from altamira_gen.planning.functional_planner import FunctionalPlanner
from altamira_gen.planning.llm_schemas import (
    BatchFlowSemantic,
    ColumnSemantic,
    OnlineFlowSemantic,
    PlannerResponse,
    ProgramSemantic,
    RuleSemantic,
    SystemSemantic,
    TableSemantic,
)
from altamira_gen.planning.logical_ids import generate_logical_ids

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

FIXTURE_DIR = Path(__file__).parents[2] / "fixtures" / "blueprints"


def _make_request(
    complexity: ComplexityLevel = ComplexityLevel.BAJA,
    unit: str = "Préstamos",
) -> GenerationRequest:
    return GenerationRequest(complexity=complexity, unit=unit, provider="openai", seed=42)


def _make_counts_baja() -> ArtifactCounts:
    return ArtifactCounts(
        num_systems=1,
        programs_per_system=[2],
        copybooks_per_system=[1],
        num_tables=2,
        num_jobs=1,
        num_procs=0,
        num_bms_maps=0,
        num_online_flows=0,
        num_batch_flows=1,
        num_rules=2,
    )


def _make_allocation_baja() -> QuantityAllocation:
    counts = _make_counts_baja()
    return QuantityAllocation(
        counts=counts,
        targets=MetricTargets(
            loc_by_program=[2000, 1500],
            cyclomatic_by_program=[8, 6],
            coupling_by_program=[10, 7],
        ),
        names=AllocatedNames(
            systems=["PRES01"],
            programs_by_system=[["PREP001", "PREP002"]],
            copybooks_by_system=[["PREC001"]],
            tables=["PRET001", "PRET002"],
            jobs=["PREJ001"],
            procs=[],
            bms_maps=[],
        ),
    )


def _col() -> ColumnSemantic:
    return ColumnSemantic(
        name="ID", db2_type="INTEGER", nullable=False, primary_key=True, description="PK"
    )


def _valid_planner_response(allocation: QuantityAllocation) -> PlannerResponse:
    """Construye una PlannerResponse mínima que pasa la validación."""
    logical_ids = generate_logical_ids(allocation.counts)
    systems = [
        SystemSemantic(
            id=sid,
            functional_name=f"Sistema bancario {i + 1}",
            purpose="Sistema de procesamiento de datos bancarios",
        )
        for i, sid in enumerate(logical_ids.system_ids)
    ]
    programs = [
        ProgramSemantic(
            id=pid,
            program_type="BATCH",
            functional_name=f"Programa de procesamiento {pid}",
            purpose="Procesa transacciones del sistema bancario",
            table_ids=[],
            calls_external=[],
            rule_ids=[],
        )
        for pid in logical_ids.all_program_ids
    ]
    rules = [
        RuleSemantic(
            id=rid,
            program_id=logical_ids.all_program_ids[0],
            paragraph=f"PARRAFO-{i + 1:03d}",
            name=f"Regla de validación {rid}",
            description=f"Valida que el campo de entrada {rid} cumpla los requisitos normativos",
            condition_expression=f"CAMPO-{i + 1} > 0",
            condition_input_fields=[f"CAMPO-{i + 1}"],
            action_description=f"Rechazar la operación con código ERR-{i + 1:03d}",
        )
        for i, rid in enumerate(logical_ids.rule_ids)
    ]
    tables = [
        TableSemantic(
            id=tid,
            description=f"Tabla de datos bancarios {tid}",
            columns=[_col()],
            primary_keys=["ID"],
        )
        for tid in logical_ids.table_ids
    ]
    batch_flows = [
        BatchFlowSemantic(
            id=fid,
            name=f"Flujo batch {fid}",
            description="Proceso diario de actualización de datos",
            job_id=logical_ids.job_ids[0],
            step_program_ids=[logical_ids.all_program_ids[0]],
            frequency="DAILY",
        )
        for fid in logical_ids.batch_flow_ids
    ]
    online_flows = [
        OnlineFlowSemantic(
            id=fid,
            name=f"Flujo online {fid}",
            description="Transacción bancaria online en tiempo real",
            dialog_program_id=logical_ids.all_program_ids[0],
            bms_map_id=logical_ids.bms_ids[0] if logical_ids.bms_ids else None,
        )
        for fid in logical_ids.online_flow_ids
    ]
    return PlannerResponse(
        systems=systems,
        programs=programs,
        rules=rules,
        tables=tables,
        batch_flows=batch_flows,
        online_flows=online_flows,
    )


def _make_planner(
    tmp_path: Path,
    llm_response: PlannerResponse | None = None,
    raise_error: LLMError | None = None,
) -> FunctionalPlanner:
    if llm_response is not None:
        provider = FakeLLMProvider(fixed_response=llm_response)
    elif raise_error is not None:
        provider = FakeLLMProvider(raise_error=raise_error)
    else:
        provider = None
    return FunctionalPlanner(
        llm_provider=provider,
        runs_dir=tmp_path / "runs",
    )


# ---------------------------------------------------------------------------
# load_blueprint_from_file — archivo válido
# ---------------------------------------------------------------------------


def test_load_blueprint_from_fixture_baja(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "prestamos_baja.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_baja()
    bp = planner.load_blueprint_from_file(fixture, _make_request(), alloc)
    assert isinstance(bp, PackageBlueprint)


def test_load_blueprint_sets_run_id(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "prestamos_baja.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_baja()
    bp = planner.load_blueprint_from_file(fixture, _make_request(), alloc)
    assert bp.run_id  # no vacío
    # El run_id debe ser un UUID nuevo (no el del fixture)
    assert bp.run_id != "run-prestamos-baja-001"


def test_load_blueprint_creates_run_directory(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "prestamos_baja.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_baja()
    bp = planner.load_blueprint_from_file(fixture, _make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    assert run_dir.exists()


def test_load_blueprint_saves_blueprint_json(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "prestamos_baja.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_baja()
    bp = planner.load_blueprint_from_file(fixture, _make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    assert (run_dir / "blueprint.json").exists()


def test_load_blueprint_saves_metadata_json(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "prestamos_baja.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_baja()
    bp = planner.load_blueprint_from_file(fixture, _make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    assert (run_dir / "run-metadata.json").exists()
    meta = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert meta["status"] == "COMPLETED"
    assert meta["provider"] == "file"


# ---------------------------------------------------------------------------
# load_blueprint_from_file — errores
# ---------------------------------------------------------------------------


def test_load_blueprint_nonexistent_file_raises(tmp_path: Path) -> None:
    planner = _make_planner(tmp_path)
    with pytest.raises(BlueprintFileError):
        planner.load_blueprint_from_file(
            tmp_path / "no_existe.json",
            _make_request(),
            _make_allocation_baja(),
        )


def test_load_blueprint_invalid_json_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{esto no es json}", encoding="utf-8")
    planner = _make_planner(tmp_path)
    with pytest.raises(BlueprintFileError):
        planner.load_blueprint_from_file(bad_file, _make_request(), _make_allocation_baja())


def test_load_blueprint_valid_json_but_invalid_schema_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "empty.json"
    bad_file.write_text("{}", encoding="utf-8")
    planner = _make_planner(tmp_path)
    with pytest.raises(BlueprintFileError):
        planner.load_blueprint_from_file(bad_file, _make_request(), _make_allocation_baja())


# ---------------------------------------------------------------------------
# create_blueprint — sin proveedor LLM
# ---------------------------------------------------------------------------


def test_create_blueprint_without_provider_raises(tmp_path: Path) -> None:
    planner = FunctionalPlanner(llm_provider=None, runs_dir=tmp_path / "runs")
    with pytest.raises(PlannerError):
        planner.create_blueprint(_make_request(), _make_allocation_baja())


# ---------------------------------------------------------------------------
# create_blueprint — proveedor LLM válido (FakeLLMProvider)
# ---------------------------------------------------------------------------


def test_create_blueprint_returns_package_blueprint(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    assert isinstance(bp, PackageBlueprint)


def test_create_blueprint_has_systems(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    assert len(bp.systems) == 1


def test_create_blueprint_has_programs(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    total_progs = sum(len(s.programs) for s in bp.systems)
    assert total_progs == 2


def test_create_blueprint_has_rules(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    assert len(bp.rules) == 2


def test_create_blueprint_has_batch_flows(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    assert len(bp.batch_flows) == 1


def test_create_blueprint_has_correct_complexity(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    assert bp.complexity == ComplexityLevel.BAJA


def test_create_blueprint_has_correct_unit_name(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(unit="Cuentas"), alloc)
    assert bp.unit_name == "Cuentas"


def test_create_blueprint_persists_run_dir(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    assert run_dir.exists()
    assert (run_dir / "blueprint.json").exists()


def test_create_blueprint_saves_metadata_completed(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp = planner.create_blueprint(_make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    meta = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert meta["status"] == "COMPLETED"


def test_create_blueprint_run_id_is_unique(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = _make_planner(tmp_path, llm_response=response)
    bp1 = planner.create_blueprint(_make_request(), alloc)
    response2 = _valid_planner_response(alloc)
    planner2 = _make_planner(tmp_path, llm_response=response2)
    bp2 = planner2.create_blueprint(_make_request(), alloc)
    assert bp1.run_id != bp2.run_id


def test_create_blueprint_no_raw_prompts_in_run_dir(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    response = _valid_planner_response(alloc)
    planner = FunctionalPlanner(
        llm_provider=FakeLLMProvider(fixed_response=response),
        runs_dir=tmp_path / "runs",
        debug_persist_prompts=False,
    )
    bp = planner.create_blueprint(_make_request(), alloc)
    run_dir = tmp_path / "runs" / bp.run_id
    for fpath in run_dir.iterdir():
        content = fpath.read_text(encoding="utf-8")
        assert "system_prompt" not in content
        assert "user_prompt" not in content


# ---------------------------------------------------------------------------
# create_blueprint — reparación (repair cycle)
# ---------------------------------------------------------------------------


def _invalid_response_invented_ids(allocation: QuantityAllocation) -> PlannerResponse:
    """Respuesta con IDs inventados que fallarán la validación."""
    logical_ids = generate_logical_ids(allocation.counts)
    systems = [
        SystemSemantic(
            id="SYS-999",  # inventado
            functional_name="Sistema inventado",
            purpose="Sistema no preasignado para prueba de reparación",
        )
    ]
    programs = [
        ProgramSemantic(
            id=pid,
            program_type="BATCH",
            functional_name=f"Programa {pid}",
            purpose="Procesa transacciones del sistema bancario",
        )
        for pid in logical_ids.all_program_ids
    ]
    rules = [
        RuleSemantic(
            id=rid,
            program_id=logical_ids.all_program_ids[0],
            paragraph="PARRAFO-001",
            name=f"Regla {rid}",
            description=f"Valida que el campo {rid} cumpla los requisitos normativos",
            condition_expression="CAMPO > 0",
            action_description="Rechazar la operación con código de error",
        )
        for rid in logical_ids.rule_ids
    ]
    tables = [
        TableSemantic(
            id=tid,
            description="Tabla de datos",
            columns=[_col()],
            primary_keys=["ID"],
        )
        for tid in logical_ids.table_ids
    ]
    batch_flows = [
        BatchFlowSemantic(
            id=fid,
            name=f"Flujo {fid}",
            description="Proceso batch",
            job_id=logical_ids.job_ids[0],
            step_program_ids=[logical_ids.all_program_ids[0]],
            frequency="DAILY",
        )
        for fid in logical_ids.batch_flow_ids
    ]
    return PlannerResponse(
        systems=systems,
        programs=programs,
        rules=rules,
        tables=tables,
        batch_flows=batch_flows,
        online_flows=[],
    )


class _TwoCallProvider:
    """Proveedor que retorna una respuesta inválida la primera vez, válida la segunda."""

    def __init__(self, bad: PlannerResponse, good: PlannerResponse) -> None:
        self._calls = 0
        self._bad = bad
        self._good = good

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type,
        temperature: float = 0.0,
    ) -> PlannerResponse:
        self._calls += 1
        if self._calls == 1:
            return self._bad
        return self._good


class _AlwaysBadProvider:
    """Proveedor que siempre retorna una respuesta con IDs inventados."""

    def __init__(self, bad: PlannerResponse) -> None:
        self._bad = bad

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type,
        temperature: float = 0.0,
    ) -> PlannerResponse:
        return self._bad


def test_repair_cycle_succeeds_on_second_call(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    bad = _invalid_response_invented_ids(alloc)
    good = _valid_planner_response(alloc)
    provider = _TwoCallProvider(bad, good)
    planner = FunctionalPlanner(
        llm_provider=provider,  # type: ignore[arg-type]
        runs_dir=tmp_path / "runs",
    )
    bp = planner.create_blueprint(_make_request(), alloc)
    assert isinstance(bp, PackageBlueprint)


def test_repair_exhausted_raises_error(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    bad = _invalid_response_invented_ids(alloc)
    provider = _AlwaysBadProvider(bad)
    planner = FunctionalPlanner(
        llm_provider=provider,  # type: ignore[arg-type]
        runs_dir=tmp_path / "runs",
    )
    with pytest.raises(RepairExhaustedError):
        planner.create_blueprint(_make_request(), alloc)


def test_repair_exhausted_saves_failed_metadata(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    bad = _invalid_response_invented_ids(alloc)
    provider = _AlwaysBadProvider(bad)
    planner = FunctionalPlanner(
        llm_provider=provider,  # type: ignore[arg-type]
        runs_dir=tmp_path / "runs",
    )
    with pytest.raises(RepairExhaustedError):
        planner.create_blueprint(_make_request(), alloc)
    # Debe haber exactamente un run directory con metadata FAILED
    runs_dir = tmp_path / "runs"
    run_dirs = [d for d in runs_dir.iterdir() if d.is_dir()]
    assert len(run_dirs) == 1
    meta = json.loads((run_dirs[0] / "run-metadata.json").read_text(encoding="utf-8"))
    assert meta["status"] == "FAILED"


# ---------------------------------------------------------------------------
# Fixture MEDIA
# ---------------------------------------------------------------------------


def _make_counts_media() -> ArtifactCounts:
    return ArtifactCounts(
        num_systems=2,
        programs_per_system=[4, 4],
        copybooks_per_system=[3, 2],
        num_tables=8,
        num_jobs=3,
        num_procs=1,
        num_bms_maps=2,
        num_online_flows=2,
        num_batch_flows=3,
        num_rules=16,
    )


def _make_allocation_media() -> QuantityAllocation:
    counts = _make_counts_media()
    return QuantityAllocation(
        counts=counts,
        targets=MetricTargets(
            loc_by_program=[5200, 3100, 3600, 2400, 6800, 4500, 3200, 2100],
            cyclomatic_by_program=[18, 12, 14, 9, 24, 16, 11, 8],
            coupling_by_program=[28, 16, 18, 12, 35, 22, 15, 10],
        ),
        names=AllocatedNames(
            systems=["CUES01", "CUES02"],
            programs_by_system=[
                ["CUEP001", "CUEP002", "CUEP003", "CUEP004"],
                ["CUEP005", "CUEP006", "CUEP007", "CUEP008"],
            ],
            copybooks_by_system=[
                ["CUEC001", "CUEC002", "CUEC003"],
                ["CUEC004", "CUEC005"],
            ],
            tables=["CUET001", "CUET002", "CUET003", "CUET004",
                    "CUET005", "CUET006", "CUET007", "CUET008"],
            jobs=["CUEJ001", "CUEJ002", "CUEJ003"],
            procs=["CUER001"],
            bms_maps=["CUEM001", "CUEM002"],
        ),
    )


def test_load_fixture_cuentas_media(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "cuentas_media.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_media()
    req = GenerationRequest(
        complexity=ComplexityLevel.MEDIA,
        unit="Cuentas",
        provider="openai",
        seed=99,
    )
    bp = planner.load_blueprint_from_file(fixture, req, alloc)
    assert isinstance(bp, PackageBlueprint)
    assert bp.complexity == ComplexityLevel.MEDIA
    assert bp.unit_name == "Cuentas"
    assert len(bp.systems) == 2


def test_load_fixture_cuentas_media_has_16_rules(tmp_path: Path) -> None:
    fixture = FIXTURE_DIR / "cuentas_media.json"
    planner = _make_planner(tmp_path)
    alloc = _make_allocation_media()
    req = GenerationRequest(
        complexity=ComplexityLevel.MEDIA,
        unit="Cuentas",
        provider="openai",
        seed=99,
    )
    bp = planner.load_blueprint_from_file(fixture, req, alloc)
    assert len(bp.rules) == 16


# ---------------------------------------------------------------------------
# _resolve_module_code
# ---------------------------------------------------------------------------


def test_resolve_module_code_uses_first_system_name(tmp_path: Path) -> None:
    alloc = _make_allocation_baja()
    code = FunctionalPlanner._resolve_module_code(alloc)
    assert code == "PRE"


def test_resolve_module_code_fallback_gen() -> None:
    from unittest.mock import MagicMock

    alloc = MagicMock()
    alloc.names.systems = []
    code = FunctionalPlanner._resolve_module_code(alloc)
    assert code == "GEN"
