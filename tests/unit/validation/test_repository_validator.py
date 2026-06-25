"""Pruebas para AltamiraRepositoryValidator."""


from altamira_gen.validation.repository import AltamiraRepositoryValidator


def test_mapeo_exists_no_error(full_workspace):
    issues = AltamiraRepositoryValidator().validate(full_workspace)
    repo004 = [i for i in issues if i.code == "REPO-004"]
    assert repo004 == []


def test_missing_mapeo_is_error(full_workspace):
    ws = full_workspace.workspace
    (ws / "03-repositorio" / "mapeo-componentes.xml").unlink()
    issues = AltamiraRepositoryValidator().validate(full_workspace)
    assert any(i.code == "REPO-004" for i in issues)


def test_rule_without_xml_validation_no_repo003(full_workspace):
    # El blueprint de conftest no tiene xml_validation_id en la regla
    issues = AltamiraRepositoryValidator().validate(full_workspace)
    repo003 = [i for i in issues if i.code == "REPO-003"]
    assert repo003 == []


def test_rule_with_xml_validation_file_missing(tmp_path):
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
        id="bp-x",
        run_id="run-x",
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
                        target_loc=100,
                        target_cyclomatic=1,
                        target_coupling=0,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="TSTC001")],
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
        jobs=[JobDefinition(id="JOB-001", physical_name="TSTJ001")],
        batch_flows=[
            BatchFlow(id="BF-001", name="F", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="R",
                condition=RuleCondition(expression="x>0"),
                action=RuleAction(description="ok"),
                priority=1,
                xml_validation_id="VALID001",
            )
        ],
    )
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "03-repositorio").mkdir(parents=True)
    (ws / "03-repositorio" / "mapeo-componentes.xml").write_text(
        "<mapeo/>", encoding="utf-8"
    )
    ctx = ValidationContext(workspace=ws, run_dir=tmp_path, blueprint=bp, registry=registry)
    issues = AltamiraRepositoryValidator().validate(ctx)
    # VALID001 está registrado como VALIDACION pero el archivo no existe
    assert any(i.code == "REPO-003" for i in issues)
