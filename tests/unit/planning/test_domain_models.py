"""Pruebas de los modelos de dominio blueprint (BusinessRule, TableDefinition, etc.)."""

import pytest

from altamira_gen.domain.blueprint import (
    BatchFlow,
    BmsDefinition,
    BusinessRule,
    ColumnDefinition,
    CopybookDefinition,
    ExternalDependency,
    IndexDefinition,
    JobDefinition,
    OnlineFlow,
    PackageBlueprint,
    ProcDefinition,
    ProgramBlueprint,
    ProgramType,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import ComplexityLevel

# ---------------------------------------------------------------------------
# BusinessRule
# ---------------------------------------------------------------------------


def _make_rule(rule_id: str = "RN-001") -> BusinessRule:
    return BusinessRule(
        id=rule_id,
        name="Validación de saldo",
        condition=RuleCondition(expression="SALDO >= 0", input_fields=["SALDO"]),
        action=RuleAction(description="Rechazar operación", error_code="ERR-001"),
        priority=1,
    )


def test_business_rule_valid_id() -> None:
    rule = _make_rule("RN-001")
    assert rule.id == "RN-001"


def test_business_rule_valid_id_range() -> None:
    _make_rule("RN-999")  # debe funcionar


def test_business_rule_invalid_id_format() -> None:
    with pytest.raises(Exception):
        _make_rule("001")  # sin prefijo RN-


def test_business_rule_invalid_id_too_short() -> None:
    with pytest.raises(Exception):
        _make_rule("RN-01")  # solo 2 dígitos


def test_business_rule_defaults() -> None:
    rule = _make_rule()
    assert rule.description == ""
    assert rule.regulation_id is None
    assert rule.program_id is None
    assert rule.test_cases == []


def test_business_rule_with_regulation() -> None:
    rule = BusinessRule(
        id="RN-002",
        name="Límite tarjeta",
        condition=RuleCondition(expression="MONTO <= LIMITE", input_fields=["MONTO", "LIMITE"]),
        action=RuleAction(description="Autorizar", error_code=None),
        priority=2,
        regulation_id="LEY-AR-25065",
    )
    assert rule.regulation_id == "LEY-AR-25065"


# ---------------------------------------------------------------------------
# TableDefinition
# ---------------------------------------------------------------------------


def _make_table() -> TableDefinition:
    return TableDefinition(
        id="table-001",
        physical_name="PRET001",
        schema_name="DBOALT",
        description="Tabla de cuentas",
        columns=[
            ColumnDefinition(
                name="ID_CUENTA", db2_type="INTEGER", nullable=False, primary_key=True
            ),
            ColumnDefinition(name="SALDO", db2_type="DECIMAL", length=15, scale=2),
        ],
        primary_keys=["ID_CUENTA"],
    )


def test_table_definition_valid() -> None:
    table = _make_table()
    assert table.physical_name == "PRET001"
    assert table.qualified_name == "DBOALT.PRET001"


def test_table_definition_qualified_name() -> None:
    table = TableDefinition(id="t1", physical_name="PRET002", schema_name="MYSCH")
    assert table.qualified_name == "MYSCH.PRET002"


def test_column_definition_valid() -> None:
    col = ColumnDefinition(name="COD_EST", db2_type="CHAR", length=2, nullable=False)
    assert col.name == "COD_EST"
    assert col.primary_key is False


def test_table_with_index() -> None:
    idx = IndexDefinition(name="IDX001", columns=["ID_CUENTA"], unique=True)
    table = _make_table()
    table = table.model_copy(update={"indexes": [idx]})
    assert table.indexes[0].unique is True


def test_table_physical_name_max_length() -> None:
    with pytest.raises(Exception):
        TableDefinition(
            id="t",
            physical_name="NOMBRE_DE_TABLA_EXCEDE_MAX_18_CHARS",
        )


# ---------------------------------------------------------------------------
# CopybookDefinition
# ---------------------------------------------------------------------------


def test_copybook_definition_valid() -> None:
    cb = CopybookDefinition(id="cb-001", physical_name="PREC001")
    assert cb.physical_name == "PREC001"
    assert cb.copybook_type == "WORKING_STORAGE"


def test_copybook_physical_name_max_9() -> None:
    with pytest.raises(Exception):
        CopybookDefinition(id="cb", physical_name="TOOLONG999")  # 10 chars — excede límite


# ---------------------------------------------------------------------------
# ProgramBlueprint
# ---------------------------------------------------------------------------


def test_program_blueprint_valid() -> None:
    prog = ProgramBlueprint(
        id="prog-001",
        physical_name="PREP001",
        program_type=ProgramType.BATCH,
        target_loc=2000,
        target_cyclomatic=5,
        target_coupling=10,
    )
    assert prog.program_type == ProgramType.BATCH
    assert prog.physical_name == "PREP001"


def test_program_blueprint_physical_name_max_9() -> None:
    with pytest.raises(Exception):
        ProgramBlueprint(
            id="p",
            physical_name="TOOLONG999",  # 10 chars — excede límite de 9
            program_type=ProgramType.BATCH,
            target_loc=100,
            target_cyclomatic=1,
            target_coupling=0,
        )


def test_program_type_enum_values() -> None:
    assert ProgramType.BATCH == "BATCH"
    assert ProgramType.ONLINE == "ONLINE"
    assert ProgramType.SUBROUTINE == "SUBROUTINE"


# ---------------------------------------------------------------------------
# JobDefinition, ProcDefinition, BmsDefinition
# ---------------------------------------------------------------------------


def test_job_definition_valid() -> None:
    job = JobDefinition(id="job-001", physical_name="PREJ001", description="Job diario")
    assert job.physical_name == "PREJ001"


def test_proc_definition_valid() -> None:
    proc = ProcDefinition(id="proc-001", physical_name="PRER001", parameters=["PARM1"])
    assert len(proc.parameters) == 1


def test_bms_definition_valid() -> None:
    bms = BmsDefinition(
        id="bms-001",
        physical_name="PREM001",
        map_name="PREM01M",
        transaction_id="PRE1",
    )
    assert bms.transaction_id == "PRE1"


def test_bms_transaction_id_max_4() -> None:
    with pytest.raises(Exception):
        BmsDefinition(
            id="bms",
            physical_name="PREM001",
            map_name="PREM01M",
            transaction_id="PREXX",  # 5 chars — excede máximo de 4
        )


# ---------------------------------------------------------------------------
# BatchFlow, OnlineFlow
# ---------------------------------------------------------------------------


def test_batch_flow_valid() -> None:
    flow = BatchFlow(
        id="bf-001",
        name="Proceso diario",
        job_id="job-001",
        step_program_ids=["prog-001", "prog-002"],
        frequency="DAILY",
    )
    assert flow.frequency == "DAILY"


def test_online_flow_valid() -> None:
    flow = OnlineFlow(
        id="of-001",
        name="Consulta saldo",
        transaction_id="PRE1",
        bms_map_id="bms-001",
    )
    assert flow.bms_map_id == "bms-001"


# ---------------------------------------------------------------------------
# ExternalDependency
# ---------------------------------------------------------------------------


def test_external_dependency_valid() -> None:
    dep = ExternalDependency(name="SORT", dep_type="PROGRAM")
    assert dep.dep_type == "PROGRAM"


# ---------------------------------------------------------------------------
# SystemBlueprint
# ---------------------------------------------------------------------------


def test_system_blueprint_valid() -> None:
    prog = ProgramBlueprint(
        id="p1", physical_name="PREP001", program_type=ProgramType.BATCH,
        target_loc=1000, target_cyclomatic=3, target_coupling=5,
    )
    sys_bp = SystemBlueprint(
        id="sys-001",
        physical_name="PRES01",
        programs=[prog],
    )
    assert len(sys_bp.programs) == 1


# ---------------------------------------------------------------------------
# PackageBlueprint mínimo
# ---------------------------------------------------------------------------


def test_package_blueprint_minimal() -> None:
    bp = PackageBlueprint(
        id="bp-001",
        run_id="run-001",
        complexity=ComplexityLevel.BAJA,
        unit_name="Préstamos",
        module_code="PRE",
    )
    assert bp.complexity == ComplexityLevel.BAJA
    assert bp.systems == []
    assert bp.rules == []


def test_package_blueprint_invalid_module_code() -> None:
    with pytest.raises(Exception):
        PackageBlueprint(
            id="bp",
            run_id="run",
            complexity=ComplexityLevel.BAJA,
            unit_name="Test",
            module_code="pr",  # minúsculas — inválido
        )
