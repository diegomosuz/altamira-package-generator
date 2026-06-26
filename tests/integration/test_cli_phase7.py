"""Tests de integración para Fase 7 — Validación y reparación vía CLI."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from altamira_gen.cli import app
from altamira_gen.config import get_settings


@pytest.fixture(autouse=True)
def _clear_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def runner():
    return CliRunner()


# ---------------------------------------------------------------------------
# Helper para construir workspace mínimo con blueprint
# ---------------------------------------------------------------------------


def _write_minimal_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """Crea un workspace BAJA mínimo y devuelve (workspace, blueprint_path)."""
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

    bp = PackageBlueprint(
        id="bp-p7test",
        run_id="run-p7test",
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
                        physical_name="ARPTST001",
                        program_type="BATCH",
                        target_loc=100,
                        target_cyclomatic=1,
                        target_coupling=0,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="ARCTST001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[
                            ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)
                        ],
                    )
                ],
            )
        ],
        jobs=[JobDefinition(id="JOB-001", physical_name="ARJTST001")],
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
                program_id="PGM-001",
            )
        ],
    )

    # Blueprint JSON
    bp_path = tmp_path / "blueprint.json"
    bp_path.write_text(bp.model_dump_json(indent=2), encoding="utf-8")

    # Workspace
    ws = tmp_path / "workspace"
    for layer in [
        "01-codigo/cobol",
        "01-codigo/copybooks",
        "01-codigo/dclgen",
        "01-codigo/jcl",
        "02-parametria/ddl",
        "02-parametria/snapshots",
        "02-parametria/metadata",
        "03-repositorio/validaciones",
        "04-batch/controlm",
    ]:
        (ws / layer).mkdir(parents=True, exist_ok=True)

    (ws / "01-codigo/cobol/ARPTST001.cbl").write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. ARPTST001.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-X PIC 9(4) VALUE ZERO.\n"
        "       PROCEDURE DIVISION.\n"
        "       0000-INICIO.\n"
        "           IF WS-X > 0\n"
        "               MOVE 1 TO WS-X\n"
        "           END-IF.\n"
        "           STOP RUN.\n",
        encoding="utf-8",
    )
    (ws / "01-codigo/copybooks/ARCTST001.cpy").write_text(
        "       01  WS-COPY PIC X(10).\n", encoding="utf-8"
    )
    (ws / "01-codigo/dclgen/ARDTST001.dclgen").write_text(
        "       01  DCLTSTTAB1.\n           10 ID PIC 9(9).\n",
        encoding="utf-8",
    )
    (ws / "01-codigo/jcl/ARJTST001.jcl").write_text(
        "//ARJTST001 JOB\n//STEP1 EXEC PGM=ARPTST001\n//SYSOUT DD SYSOUT=*\n",
        encoding="utf-8",
    )
    (ws / "02-parametria/ddl/TSTTAB1.sql").write_text(
        "CREATE TABLE DBOALT.TSTTAB1 (\n"
        "    ID INTEGER NOT NULL,\n"
        "    PRIMARY KEY (ID)\n);\n",
        encoding="utf-8",
    )
    (ws / "02-parametria/snapshots/TSTTAB1.csv").write_text(
        "ID\n1\n", encoding="utf-8"
    )
    (ws / "02-parametria/metadata/TSTTAB1-META.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<snapshot-metadata><tabla>TSTTAB1</tabla>"
        "<datos-sinteticos>true</datos-sinteticos></snapshot-metadata>\n",
        encoding="utf-8",
    )
    (ws / "03-repositorio/validaciones/VAL-AR-TST-001.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<validacion><id>VAL-AR-TST-001</id>"
        "<regla>RN-001</regla></validacion>\n",
        encoding="utf-8",
    )
    (ws / "03-repositorio/mapeo-componentes.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><mapeo/>\n',
        encoding="utf-8",
    )
    (ws / "04-batch/controlm/CMD_AR_TST_001.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<DEFTABLE><JOB JOBNAME="ARJTST001"/></DEFTABLE>\n',
        encoding="utf-8",
    )

    return ws, bp_path


# ---------------------------------------------------------------------------
# Tests del comando validate
# ---------------------------------------------------------------------------


def test_validate_command_exits_0_with_no_errors(tmp_path, runner, monkeypatch):
    ws, bp_path = _write_minimal_workspace(tmp_path)
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    result = runner.invoke(
        app, ["validate", str(ws), "--blueprint-file", str(bp_path)]
    )
    assert result.exit_code == 0, result.output


def test_validate_command_exits_1_with_errors(tmp_path, runner, monkeypatch):
    ws, bp_path = _write_minimal_workspace(tmp_path)
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    # Romper el XML de Control-M
    ctm = ws / "04-batch" / "controlm" / "CMD_AR_TST_001.xml"
    ctm.write_text("<unclosed>", encoding="utf-8")
    result = runner.invoke(
        app, ["validate", str(ws), "--blueprint-file", str(bp_path)]
    )
    assert result.exit_code == 1


def test_validate_without_blueprint_file_exits_0(tmp_path, runner, monkeypatch):
    ws, _ = _write_minimal_workspace(tmp_path)
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    # Sin --blueprint-file y sin blueprint.json local → aviso pero exit 0
    result = runner.invoke(app, ["validate", str(ws)])
    assert result.exit_code == 0


def test_validate_output_contains_error_count(tmp_path, runner, monkeypatch):
    ws, bp_path = _write_minimal_workspace(tmp_path)
    monkeypatch.setenv("ALTAMIRA_GEN_RUNS_DIR", str(tmp_path / "runs"))
    result = runner.invoke(
        app, ["validate", str(ws), "--blueprint-file", str(bp_path)]
    )
    assert "errores" in result.output.lower() or "warnings" in result.output.lower()


# ---------------------------------------------------------------------------
# Tests de ValidationSuite directamente
# ---------------------------------------------------------------------------


def test_suite_runs_on_clean_workspace(tmp_path):
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from altamira_gen.validation.models import ValidationContext
    from altamira_gen.validation.suite import ValidationSuite

    ws, bp_path = _write_minimal_workspace(tmp_path)
    bp_data = json.loads(bp_path.read_text(encoding="utf-8"))
    from altamira_gen.domain.blueprint import PackageBlueprint

    bp = PackageBlueprint.model_validate(bp_data)
    registry = ArtifactRegistry(bp)
    ctx = ValidationContext(
        workspace=ws,
        run_dir=tmp_path,
        blueprint=bp,
        registry=registry,
    )
    suite = ValidationSuite()
    report = suite.run(ctx)
    # Un workspace mínimo puede tener warnings pero no errores críticos de estructura
    struct_errors = report.errors_by_category(
        __import__(
            "altamira_gen.validation.models", fromlist=["ValidationCategory"]
        ).ValidationCategory.STRUCTURE
    )
    # Todos los archivos existen → no debe haber STRUCT-002
    struct002 = [i for i in struct_errors if i.code == "STRUCT-002"]
    assert struct002 == []


def test_repair_coordinator_saves_reports(tmp_path):
    from altamira_gen.domain.blueprint import PackageBlueprint
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from altamira_gen.repair.coordinator import RepairCoordinator

    ws, bp_path = _write_minimal_workspace(tmp_path)
    bp_data = json.loads(bp_path.read_text(encoding="utf-8"))
    bp = PackageBlueprint.model_validate(bp_data)
    registry = ArtifactRegistry(bp)

    coord = RepairCoordinator(
        blueprint=bp,
        registry=registry,
        workspace=ws,
        run_dir=tmp_path,
    )
    coord.run()
    assert (tmp_path / "validation-report.json").is_file()
    assert (tmp_path / "validation" / "cycle-0-report.json").is_file()
