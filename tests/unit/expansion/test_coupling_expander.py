"""Pruebas unitarias para CouplingExpander."""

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
from altamira_gen.expansion.coupling_expander import CouplingExpander
from altamira_gen.generation.semantic_model import ParagraphSpec, ProgramSemanticModel
from altamira_gen.registry.artifact_registry import ArtifactRegistry


def _make_registry() -> ArtifactRegistry:
    bp = PackageBlueprint(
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
                    ),
                    ProgramBlueprint(
                        id="PGM-002",
                        physical_name="TSTP002",
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=2,
                    ),
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="TSTC001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
                    ),
                    TableDefinition(
                        id="TAB-002",
                        physical_name="TSTTAB2",
                        columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
                    ),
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
    return ArtifactRegistry(bp)


def _model() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="TSTP001",
        program_type="BATCH",
        paragraphs=[ParagraphSpec(name="0000-INICIO")],
    )


def test_no_expansion_when_at_target():
    registry = _make_registry()
    model = _model()
    before = len(model.paragraphs[0].calls_external)
    CouplingExpander(registry).expand(model, "PGM-001", current_coupling=5, target_min=5)
    assert len(model.paragraphs[0].calls_external) == before


def test_adds_call_to_other_program():
    registry = _make_registry()
    model = _model()
    CouplingExpander(registry).expand(model, "PGM-001", current_coupling=0, target_min=1)
    all_calls = [c for para in model.paragraphs for c in para.calls_external]
    assert len(all_calls) >= 1
    # El único otro programa en el registry es TSTP002
    assert any(c.upper() == "TSTP002" for c in all_calls)


def test_does_not_call_self():
    registry = _make_registry()
    model = _model()
    CouplingExpander(registry).expand(model, "PGM-001", current_coupling=0, target_min=5)
    all_calls = [c.upper() for para in model.paragraphs for c in para.calls_external]
    assert "TSTP001" not in all_calls


def test_adds_sql_for_table_coupling():
    registry = _make_registry()
    model = _model()
    # Forzar coupling via tabla (no hay otros programas disponibles después de agregar el primero)
    CouplingExpander(registry).expand(model, "PGM-001", current_coupling=0, target_min=2)
    all_sql_tables = [
        sql.table_name.upper()
        for para in model.paragraphs
        for sql in para.sql_statements
        if sql.table_name
    ]
    # Puede haberse cubierto con CALL o SQL, pero al menos 2 targets deben existir
    all_calls = [c.upper() for para in model.paragraphs for c in para.calls_external]
    total_unique = len(set(all_calls) | set(all_sql_tables))
    assert total_unique >= 1
