"""Pruebas para BusinessRuleTraceabilityValidator."""



from altamira_gen.validation.models import ValidationSeverity
from altamira_gen.validation.traceability import BusinessRuleTraceabilityValidator


def test_rule_with_program_and_if_ok(full_workspace):
    # El COBOL mínimo de conftest ya tiene IF WS-X > 0
    issues = BusinessRuleTraceabilityValidator().validate(full_workspace)
    trace002 = [
        i
        for i in issues
        if i.code == "TRACE-002" and i.severity == ValidationSeverity.ERROR
    ]
    assert trace002 == []


def test_rule_without_program_id_is_error(full_workspace):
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
    from altamira_gen.registry.artifact_registry import ArtifactRegistry
    from altamira_gen.validation.models import ValidationContext

    bp = PackageBlueprint(
        id="bp-2",
        run_id="run-2",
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
            BatchFlow(id="BF-001", name="F", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="R sin programa",
                condition=RuleCondition(expression="x>0"),
                action=RuleAction(description="ok"),
                priority=1,
                # program_id=None → TRACE-001 error
            )
        ],
    )
    registry = ArtifactRegistry(bp)
    ws = full_workspace.workspace
    ctx = ValidationContext(workspace=ws, run_dir=ws.parent, blueprint=bp, registry=registry)
    issues = BusinessRuleTraceabilityValidator().validate(ctx)
    trace001 = [
        i
        for i in issues
        if i.code == "TRACE-001" and i.severity == ValidationSeverity.ERROR
    ]
    assert len(trace001) >= 1


def test_rule_program_no_if_evaluate_is_warning(full_workspace):
    ws = full_workspace.workspace
    cobol = ws / "01-codigo" / "cobol" / "ARPTST001.cbl"
    # Reescribir sin IF ni EVALUATE
    cobol.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. ARPTST001.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-X PIC 9(4).\n"
        "       PROCEDURE DIVISION.\n"
        "       0000-INICIO.\n"
        "           MOVE 1 TO WS-X.\n"
        "           STOP RUN.\n",
        encoding="utf-8",
    )
    issues = BusinessRuleTraceabilityValidator().validate(full_workspace)
    trace002 = [i for i in issues if i.code == "TRACE-002"]
    assert len(trace002) >= 1
