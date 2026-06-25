"""Pruebas unitarias de RunStore."""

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
from altamira_gen.planning.logical_ids import LogicalIds, generate_logical_ids
from altamira_gen.planning.run_store import RunStore

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_request() -> GenerationRequest:
    return GenerationRequest(
        complexity=ComplexityLevel.BAJA,
        unit="Préstamos",
        provider="openai",
        seed=42,
    )


def _make_counts() -> ArtifactCounts:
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
        num_rules=3,
    )


def _make_allocation(counts: ArtifactCounts) -> QuantityAllocation:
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


def _make_blueprint(run_id: str = "run-test-001") -> PackageBlueprint:
    return PackageBlueprint(
        id="bp-test-001",
        run_id=run_id,
        complexity=ComplexityLevel.BAJA,
        unit_name="Préstamos",
        module_code="PRE",
    )


def _make_logical_ids(counts: ArtifactCounts) -> LogicalIds:
    return generate_logical_ids(counts)


# ---------------------------------------------------------------------------
# init_run
# ---------------------------------------------------------------------------


def _init(store: RunStore, run_id: str) -> Path:
    counts = _make_counts()
    return store.init_run(
        run_id, _make_request(), _make_allocation(counts), _make_logical_ids(counts)
    )


def test_init_run_creates_run_directory(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-001")
    assert run_dir.exists()
    assert run_dir.is_dir()


def test_init_run_creates_request_json(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-002")
    assert (run_dir / "request.json").exists()


def test_init_run_request_json_is_parseable(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-003")
    data = json.loads((run_dir / "request.json").read_text(encoding="utf-8"))
    assert data["unit"] == "Préstamos"
    assert data["complexity"] == "BAJA"


def test_init_run_creates_allocation_json(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-004")
    assert (run_dir / "allocation.json").exists()


def test_init_run_creates_planner_input_json(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-005")
    assert (run_dir / "planner-input.json").exists()


def test_init_run_planner_input_no_raw_prompts(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-sec-001")
    content = (run_dir / "planner-input.json").read_text(encoding="utf-8")
    assert "system_prompt" not in content
    assert "user_prompt" not in content
    assert "api_key" not in content.lower()


def test_init_run_planner_input_has_logical_ids_summary(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = _init(store, "run-abc-006")
    data = json.loads((run_dir / "planner-input.json").read_text(encoding="utf-8"))
    assert "logical_ids_summary" in data
    assert "systems" in data["logical_ids_summary"]


def test_init_run_returns_correct_path(tmp_path: Path) -> None:
    runs_dir = tmp_path / "runs"
    store = RunStore(runs_dir)
    run_dir = _init(store, "run-abc-007")
    assert run_dir == runs_dir / "run-abc-007"


def test_init_run_is_idempotent(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    counts = _make_counts()
    run_id = "run-abc-008"
    req = _make_request()
    alloc = _make_allocation(counts)
    ids = _make_logical_ids(counts)
    store.init_run(run_id, req, alloc, ids)
    store.init_run(run_id, req, alloc, ids)  # segunda vez no debe fallar


# ---------------------------------------------------------------------------
# save_blueprint / load_blueprint
# ---------------------------------------------------------------------------


def test_save_blueprint_creates_file(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-bp-001"
    run_dir.mkdir(parents=True)
    bp = _make_blueprint()
    store.save_blueprint(run_dir, bp)
    assert (run_dir / "blueprint.json").exists()


def test_load_blueprint_roundtrip(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-bp-002"
    run_dir.mkdir(parents=True)
    bp = _make_blueprint("run-bp-002")
    store.save_blueprint(run_dir, bp)
    loaded = store.load_blueprint(run_dir)
    assert loaded.id == bp.id
    assert loaded.unit_name == bp.unit_name
    assert loaded.complexity == bp.complexity


def test_load_blueprint_preserves_run_id(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-bp-003"
    run_dir.mkdir(parents=True)
    bp = _make_blueprint("run-bp-003")
    store.save_blueprint(run_dir, bp)
    loaded = store.load_blueprint(run_dir)
    assert loaded.run_id == "run-bp-003"


def test_load_blueprint_missing_file_raises(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-missing"
    run_dir.mkdir(parents=True)
    with pytest.raises(Exception):
        store.load_blueprint(run_dir)


# ---------------------------------------------------------------------------
# save_metadata
# ---------------------------------------------------------------------------


def test_save_metadata_creates_file(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-meta-001"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-meta-001", "FakeLLMProvider", "gpt-test",
                        "v1", "v1", "COMPLETED")
    assert (run_dir / "run-metadata.json").exists()


def test_save_metadata_completed_status(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-meta-002"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-meta-002", "FakeLLMProvider", "gpt-test",
                        "v1", "v1", "COMPLETED")
    data = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert data["status"] == "COMPLETED"
    assert data["run_id"] == "run-meta-002"


def test_save_metadata_failed_includes_error(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-meta-003"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-meta-003", "FakeLLMProvider", "gpt-test",
                        "v1", "v1", "FAILED", error="Tiempo de espera agotado")
    data = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert data["status"] == "FAILED"
    assert "error" in data
    assert "Tiempo" in data["error"]


def test_save_metadata_no_credentials(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-sec-meta"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-sec-meta", "OpenAIProvider", "gpt-4o",
                        "v1", "v1", "COMPLETED")
    content = (run_dir / "run-metadata.json").read_text(encoding="utf-8")
    assert "api_key" not in content.lower()
    assert "sk-" not in content
    assert "bearer" not in content.lower()


def test_save_metadata_has_completed_at(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-meta-004"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-meta-004", "FakeLLMProvider", "gpt-test",
                        "v1", "v1", "COMPLETED")
    data = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert "completed_at" in data


def test_save_metadata_has_prompt_versions(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs")
    run_dir = tmp_path / "runs" / "run-meta-005"
    run_dir.mkdir(parents=True)
    store.save_metadata(run_dir, "run-meta-005", "FakeLLMProvider", "gpt-test",
                        "v1", "v1", "COMPLETED")
    data = json.loads((run_dir / "run-metadata.json").read_text(encoding="utf-8"))
    assert "prompt_versions" in data
    assert data["prompt_versions"]["system"] == "v1"
    assert data["prompt_versions"]["user"] == "v1"


# ---------------------------------------------------------------------------
# get_run_dir
# ---------------------------------------------------------------------------


def test_get_run_dir_returns_correct_path(tmp_path: Path) -> None:
    runs_dir = tmp_path / "runs"
    store = RunStore(runs_dir)
    assert store.get_run_dir("my-run") == runs_dir / "my-run"
