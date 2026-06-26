"""Pruebas para NamingValidator."""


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
from altamira_gen.validation.naming import NamingValidator


def _make_ctx(tmp_path, module_code="TST", program_name="ARPTST001", table_name="TSTTAB1"):
    bp = PackageBlueprint(
        id="bp-1",
        run_id="run-1",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code=module_code,
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name="TSTSYS",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name=program_name,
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
                        physical_name=table_name,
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
                name="R",
                condition=RuleCondition(expression="x>0"),
                action=RuleAction(description="ok"),
                priority=1,
            )
        ],
    )
    registry = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ValidationContext(
        workspace=ws, run_dir=tmp_path, blueprint=bp, registry=registry
    )


def test_valid_naming_no_issues(tmp_path):
    ctx = _make_ctx(tmp_path)
    issues = NamingValidator().validate(ctx)
    assert issues == []


def test_invalid_module_code(tmp_path):
    # Usar model_construct para eludir la validación Pydantic
    # y probar el NamingValidator directamente
    base_ctx = _make_ctx(tmp_path)
    bp = base_ctx.blueprint.model_copy(update={"module_code": "TOOLONG"})
    # Crear un contexto con module_code intencionalmente inválido
    from altamira_gen.validation.models import ValidationContext

    ctx = ValidationContext(
        workspace=base_ctx.workspace,
        run_dir=tmp_path,
        blueprint=bp,
        registry=base_ctx.registry,
    )
    issues = NamingValidator().validate(ctx)
    assert any(i.code == "NAME-001" for i in issues)


def test_program_name_too_long(tmp_path):
    from altamira_gen.registry.artifact_entry import ArtifactEntry, ArtifactType

    base_ctx = _make_ctx(tmp_path)
    # Inyectar una entrada con nombre inválido en el registro usando model_construct
    bad_entry = ArtifactEntry.model_construct(
        logical_id="PGM-BAD",
        artifact_type=ArtifactType.PROGRAM,
        physical_name="TOOLONGNAME",
        relative_path="01-codigo/cobol/TOOLONGNAME.cbl",
        is_external=False,
    )
    # Parchear el registro para agregar la entrada problemática
    base_ctx.registry._entries["PGM-BAD"] = bad_entry
    issues = NamingValidator().validate(base_ctx)
    assert any(i.code == "NAME-002" for i in issues)


def test_table_name_valid(tmp_path):
    ctx = _make_ctx(tmp_path, table_name="MYVALIDTBL1")
    issues = NamingValidator().validate(ctx)
    name_issues = [i for i in issues if i.code == "NAME-003"]
    assert name_issues == []
