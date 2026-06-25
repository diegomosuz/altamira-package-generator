"""Pruebas de integración ligeras para MetricsEngine con workspace mínimo."""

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
from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.metrics.models import MetricStatus
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.registry.artifact_registry import ArtifactRegistry


def _minimal_blueprint() -> PackageBlueprint:
    """Blueprint mínimo con 1 sistema, 1 programa, 1 tabla."""
    return PackageBlueprint(
        id="bp-test",
        run_id="run-test",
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
                copybooks=[
                    CopybookDefinition(id="CPB-001", physical_name="TSTC001")
                ],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[
                            ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True),
                        ],
                    )
                ],
            )
        ],
        jobs=[
            JobDefinition(id="JOB-001", physical_name="TSTJ001", step_program_ids=["PGM-001"])
        ],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo batch test", job_id="JOB-001", frequency="DAILY")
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


@pytest.fixture
def profile():
    return ComplexityProfileRepository().get(ComplexityLevel.BAJA)


@pytest.fixture
def blueprint():
    return _minimal_blueprint()


@pytest.fixture
def registry(blueprint):
    return ArtifactRegistry(blueprint)


def _write_simple_cobol(
    path: Path, calls: list[str] | None = None, tables: list[str] | None = None
) -> None:
    """Escribe un archivo COBOL mínimo para tests."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. TSTP001.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
        "       01  WS-X PIC 9(4) VALUE ZERO.",
        "       PROCEDURE DIVISION.",
        "       0000-INICIO.",
        "           MOVE ZERO TO WS-X.",
        "           ADD 1 TO WS-X.",
        "           IF WS-X > 0",
        "               MOVE 1 TO WS-X",
        "           END-IF.",
    ]
    if calls:
        for call in calls:
            lines.append(f"           CALL '{call}'")
            lines.append("               USING WS-X.")
    if tables:
        for table in tables:
            lines.append("           EXEC SQL")
            lines.append(f"               SELECT COUNT(*) FROM {table}")
            lines.append("           END-EXEC.")
    lines.append("           STOP RUN.")
    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_engine_computes_for_existing_file(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_simple_cobol(cobol_path)

    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    assert metrics.total_programs == 1
    pm = metrics.all_programs()[0]
    assert pm.program_id == "PGM-001"
    assert pm.physical_loc > 0
    assert pm.business_loc > 0
    assert pm.cyclomatic >= 2  # Al menos 1 IF
    assert pm.logical_loc >= pm.business_loc


def test_engine_missing_file_returns_zero_metrics(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace_empty"
    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    pm = metrics.all_programs()[0]
    assert pm.physical_loc == 0
    assert pm.business_loc == 0
    assert pm.loc_status == MetricStatus.BELOW


def test_engine_detects_call_coupling(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_simple_cobol(cobol_path, calls=["ALTAUDIT"])

    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    pm = metrics.all_programs()[0]
    assert pm.coupling >= 1


def test_engine_detects_db2_coupling(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_simple_cobol(cobol_path, tables=["TSTTAB1"])

    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    pm = metrics.all_programs()[0]
    assert pm.coupling >= 1


def test_engine_package_classification(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_simple_cobol(cobol_path)

    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    assert metrics.package_score >= 0.0
    assert metrics.package_classification is not None


def test_engine_deviations_populated_when_below(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    # No file → zero metrics → all BELOW
    engine = MetricsEngine(blueprint, registry, ws, profile)
    metrics = engine.compute()

    assert not metrics.all_in_range
    assert len(metrics.deviations) > 0


def test_engine_iteration_field(tmp_path, blueprint, registry, profile):
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    _write_simple_cobol(cobol_path)

    engine = MetricsEngine(blueprint, registry, ws, profile, iteration=2)
    metrics = engine.compute()
    assert metrics.iteration == 2
