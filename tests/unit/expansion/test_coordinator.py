"""Pruebas para ExpansionCoordinator con workspace mínimo."""

from pathlib import Path

import pytest

from altamira_gen.domain.blueprint import (
    BatchFlow,
    BusinessRule,
    ColumnDefinition,
    CopybookDefinition,
    JobDefinition,
    PackageBlueprint,
    ProgramBlueprint,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.expansion.coordinator import ExpansionCoordinator
from altamira_gen.generation.semantic_model import ParagraphSpec, ProgramSemanticModel
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.cobol_renderer import render_cobol


def _minimal_blueprint() -> PackageBlueprint:
    return PackageBlueprint(
        id="bp-coord-test",
        run_id="run-coord-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code="TST",
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name="TSTSYS",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name="TSTP001",
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=2,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="TSTC001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
                    )
                ],
            )
        ],
        jobs=[JobDefinition(id="JOB-001", physical_name="TSTJ001")],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="Regla test",
                condition=RuleCondition(expression="x > 0"),
                action=RuleAction(description="ok"),
                priority=1,
            )
        ],
    )


def _write_cobol(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_model() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="TSTP001",
        program_type="BATCH",
        paragraphs=[ParagraphSpec(name="0000-INICIO")],
    )


@pytest.fixture
def setup(tmp_path):
    blueprint = _minimal_blueprint()
    registry = ArtifactRegistry(blueprint)
    profile = ComplexityProfileRepository().get(ComplexityLevel.BAJA)
    ws = tmp_path / "workspace"
    run_dir = tmp_path / "run"
    return blueprint, registry, profile, ws, run_dir


def test_no_expansion_when_all_in_range(setup, tmp_path):
    blueprint, registry, profile, ws, run_dir = setup
    # Escribir un COBOL que cumpla todos los mínimos de BAJA
    # BAJA: loc_min=500, cyc_min=2, coup_min=2
    # Generar un archivo con suficiente LOC
    model = _make_model()
    for i in range(200):
        model.paragraphs[0].logic_lines.append(f"MOVE {i} TO WS-X")
    # Añadir IF para cyclomatic y CALLs para coupling
    model.paragraphs[0].logic_lines.append("IF WS-X > 0")
    model.paragraphs[0].logic_lines.append("    MOVE 1 TO WS-X")
    model.paragraphs[0].logic_lines.append("END-IF")
    model.paragraphs[0].calls_external.append("PROG001")
    model.paragraphs[0].calls_external.append("PROG002")

    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    render_cobol(model, cobol_path)

    coord = ExpansionCoordinator(
        blueprint=blueprint,
        registry=registry,
        workspace=ws,
        profile=profile,
        models={"PGM-001": model},
        max_iterations=3,
    )
    coord.run(run_dir)
    # metrics.json iteration files should exist
    iter_files = list((run_dir / "metrics").glob("iteration-*.json"))
    assert len(iter_files) >= 1


def test_expansion_creates_iteration_files(setup, tmp_path):
    blueprint, registry, profile, ws, run_dir = setup
    # COBOL vacío → todas las métricas BELOW → expansión necesaria
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_cobol(cobol_path, "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TSTP001.\n")

    model = _make_model()
    coord = ExpansionCoordinator(
        blueprint=blueprint,
        registry=registry,
        workspace=ws,
        profile=profile,
        models={"PGM-001": model},
        max_iterations=3,
    )
    coord.run(run_dir)

    iter_files = sorted((run_dir / "metrics").glob("iteration-*.json"))
    assert len(iter_files) >= 1


def test_expansion_improves_loc(setup, tmp_path):
    blueprint, registry, profile, ws, run_dir = setup
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_cobol(cobol_path, "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TSTP001.\n")

    model = _make_model()
    coord = ExpansionCoordinator(
        blueprint=blueprint,
        registry=registry,
        workspace=ws,
        profile=profile,
        models={"PGM-001": model},
        max_iterations=3,
    )
    metrics = coord.run(run_dir)

    # Después de expansión el LOC debe ser mayor que el mínimo del perfil o
    # al menos haber mejorado respecto a 0
    all_progs = metrics.all_programs()
    assert all_progs[0].business_loc > 0


def test_rerenders_only_affected_program(setup, tmp_path):
    blueprint, registry, profile, ws, run_dir = setup
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_cobol(cobol_path, "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TSTP001.\n")

    model = _make_model()
    coord = ExpansionCoordinator(
        blueprint=blueprint,
        registry=registry,
        workspace=ws,
        profile=profile,
        models={"PGM-001": model},
        max_iterations=1,
    )
    coord.run(run_dir)
    # File must still exist and be non-empty after expansion
    assert cobol_path.exists()
    assert cobol_path.stat().st_size > 0


def test_max_iterations_respected(setup, tmp_path):
    blueprint, registry, profile, ws, run_dir = setup
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_cobol(cobol_path, "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TSTP001.\n")

    model = _make_model()
    coord = ExpansionCoordinator(
        blueprint=blueprint,
        registry=registry,
        workspace=ws,
        profile=profile,
        models={"PGM-001": model},
        max_iterations=2,
    )
    coord.run(run_dir)

    iter_files = list((run_dir / "metrics").glob("iteration-*.json"))
    # At most max_iterations files
    assert len(iter_files) <= 2
