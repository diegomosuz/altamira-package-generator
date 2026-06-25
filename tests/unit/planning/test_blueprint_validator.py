"""Pruebas unitarias del BlueprintValidator."""

from altamira_gen.domain.models import ArtifactCounts, IssueSeverity
from altamira_gen.planning.blueprint_validator import BlueprintValidator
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
from altamira_gen.planning.regulations import RegulatoryCatalog

# ---------------------------------------------------------------------------
# Fixtures helpers
# ---------------------------------------------------------------------------

_EXTERNAL_PROGRAMS = {"ALTAUDIT", "ALTSECUR", "SORT"}


def _make_counts(
    systems: int = 1,
    programs_per_system: list[int] | None = None,
    copybooks_per_system: list[int] | None = None,
    rules: int = 2,
    tables: int = 2,
    jobs: int = 1,
    procs: int = 0,
    bms: int = 0,
    batch_flows: int = 1,
    online_flows: int = 0,
) -> ArtifactCounts:
    if programs_per_system is None:
        programs_per_system = [2] * systems
    if copybooks_per_system is None:
        copybooks_per_system = [1] * systems
    return ArtifactCounts(
        num_systems=systems,
        programs_per_system=programs_per_system,
        copybooks_per_system=copybooks_per_system,
        num_tables=tables,
        num_jobs=jobs,
        num_procs=procs,
        num_bms_maps=bms,
        num_online_flows=online_flows,
        num_batch_flows=batch_flows,
        num_rules=rules,
    )


def _col(name: str = "ID", pk: bool = True) -> ColumnSemantic:
    return ColumnSemantic(
        name=name, db2_type="INTEGER", nullable=False, primary_key=pk, description="col"
    )


def _valid_response(logical_ids) -> PlannerResponse:
    """Construye una PlannerResponse mínima válida con los IDs preasignados."""
    systems = [
        SystemSemantic(
            id=sid,
            functional_name=f"Sistema {i + 1}",
            purpose="Procesa datos bancarios",
        )
        for i, sid in enumerate(logical_ids.system_ids)
    ]
    programs = [
        ProgramSemantic(
            id=pid,
            program_type="BATCH",
            functional_name=f"Programa {pid}",
            purpose="Procesa transacciones del sistema",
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
            action_description=f"Rechazar la operación con código E{i + 1:03d}",
        )
        for i, rid in enumerate(logical_ids.rule_ids)
    ]
    tables = [
        TableSemantic(
            id=tid,
            description=f"Tabla de datos {tid}",
            columns=[_col("ID", pk=True), _col("DATO", pk=False)],
            primary_keys=["ID"],
        )
        for tid in logical_ids.table_ids
    ]
    batch_flows = [
        BatchFlowSemantic(
            id=fid,
            name=f"Flujo {fid}",
            description="Proceso batch diario",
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
            description="Transacción online",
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


# ---------------------------------------------------------------------------
# Casos base
# ---------------------------------------------------------------------------


def test_valid_response_no_errors() -> None:
    counts = _make_counts()
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
    assert errors == []


# ---------------------------------------------------------------------------
# ID checks — sistemas
# ---------------------------------------------------------------------------


def test_invented_system_id_raises_error() -> None:
    counts = _make_counts(systems=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.systems[0] = SystemSemantic(
        id="SYS-999", functional_name="Inventado", purpose="Sistema no preasignado"
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-SYS" in codes


def test_duplicate_system_id_raises_error() -> None:
    counts = _make_counts(systems=2, programs_per_system=[1, 1])
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.systems[1] = SystemSemantic(
        id=response.systems[0].id, functional_name="Dup", purpose="Sistema duplicado prueba"
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "DUP-SYS" in codes


def test_missing_system_id_raises_error() -> None:
    counts = _make_counts(systems=2, programs_per_system=[1, 1])
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.systems = response.systems[:1]  # solo SYS-001
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "MIS-SYS" in codes


# ---------------------------------------------------------------------------
# ID checks — programas
# ---------------------------------------------------------------------------


def test_invented_program_id_raises_error() -> None:
    counts = _make_counts()
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.programs[0] = ProgramSemantic(
        id="PGM-999",
        program_type="BATCH",
        functional_name="Inventado",
        purpose="Programa no preasignado para test",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-PGM" in codes


def test_missing_program_id_raises_error() -> None:
    counts = _make_counts(programs_per_system=[2])
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.programs = response.programs[:1]
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "MIS-PGM" in codes


# ---------------------------------------------------------------------------
# ID checks — reglas
# ---------------------------------------------------------------------------


def test_invented_rule_id_raises_error() -> None:
    counts = _make_counts(rules=2)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0] = RuleSemantic(
        id="RN-999",
        program_id=logical_ids.all_program_ids[0],
        paragraph="PARA-INV",
        name="Regla inventada sin asignar",
        description="Esta regla tiene un ID que no fue preasignado por el sistema",
        condition_expression="CAMPO > 0",
        action_description="Rechazar la operación con error",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-RN" in codes


def test_missing_rule_id_raises_error() -> None:
    counts = _make_counts(rules=2)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules = response.rules[:1]
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "MIS-RN" in codes


# ---------------------------------------------------------------------------
# ID checks — tablas
# ---------------------------------------------------------------------------


def test_invented_table_id_raises_error() -> None:
    counts = _make_counts(tables=2)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.tables[0] = TableSemantic(
        id="TAB-999",
        description="Tabla no asignada",
        columns=[_col()],
        primary_keys=["ID"],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-TAB" in codes


# ---------------------------------------------------------------------------
# Quantities
# ---------------------------------------------------------------------------


def test_qty_mismatch_on_extra_system() -> None:
    counts = _make_counts(systems=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    # Agregar sistema extra no preasignado
    response.systems.append(
        SystemSemantic(id="SYS-001", functional_name="Extra", purpose="Extra sistema de prueba")
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "QTY-MISMATCH" in codes or "DUP-SYS" in codes


# ---------------------------------------------------------------------------
# Regulations
# ---------------------------------------------------------------------------


def test_invalid_regulation_id_raises_error() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0] = RuleSemantic(
        id=logical_ids.rule_ids[0],
        program_id=logical_ids.all_program_ids[0],
        paragraph="PARRAFO-REG",
        name="Regla con regulación inventada",
        description="Valida que el importe cumpla la normativa NORMA-INVENTADA-9999",
        condition_expression="IMPORTE > 0",
        action_description="Rechazar si no cumple la normativa NORMA-INVENTADA-9999",
        regulation_id="NORMA-INVENTADA-9999",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-REG" in codes


def test_valid_regulation_id_no_error() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0] = RuleSemantic(
        id=logical_ids.rule_ids[0],
        program_id=logical_ids.all_program_ids[0],
        paragraph="PARRAFO-REG",
        name="Regla con regulación válida del catálogo",
        description="Valida que el importe cumpla la Ley 25246 de lavado de activos",
        condition_expression="IMPORTE > 0",
        action_description="Rechazar si no cumple la Ley 25246 sobre lavado de activos",
        regulation_id="LEY-AR-25246",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-REG" not in codes


def test_null_regulation_id_no_error() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0].regulation_id = None
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-REG" not in codes


# ---------------------------------------------------------------------------
# Cross-references
# ---------------------------------------------------------------------------


def test_xref_table_invalid_raises_error() -> None:
    counts = _make_counts(tables=2)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.programs[0] = ProgramSemantic(
        id=logical_ids.all_program_ids[0],
        program_type="BATCH",
        functional_name="Programa con tabla inválida",
        purpose="Programa que referencia una tabla no asignada para test",
        table_ids=["TAB-999"],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-TABLE" in codes


def test_xref_ext_uncataloged_is_warning() -> None:
    counts = _make_counts()
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.programs[0] = ProgramSemantic(
        id=logical_ids.all_program_ids[0],
        program_type="BATCH",
        functional_name="Programa con externo desconocido",
        purpose="Programa que llama a un programa externo no catalogado en test",
        calls_external=["PROGEXT-DESCONOCIDO"],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    warns = {i.code for i in issues if i.severity == IssueSeverity.WARNING}
    assert "XREF-EXT" in warns


def test_xref_rule_invalid_raises_error() -> None:
    counts = _make_counts(rules=2)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.programs[0] = ProgramSemantic(
        id=logical_ids.all_program_ids[0],
        program_type="BATCH",
        functional_name="Programa con regla inválida",
        purpose="Programa que referencia una regla no asignada",
        rule_ids=["RN-999"],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-RULE" in codes


def test_xref_prog_invalid_in_rule_raises_error() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0] = RuleSemantic(
        id=logical_ids.rule_ids[0],
        program_id="PGM-999",
        paragraph="PARRAFO-XREF",
        name="Regla con programa inválido",
        description="Valida que el campo de importe sea positivo según normativa",
        condition_expression="IMPORTE > 0",
        action_description="Rechazar la operación si el importe es negativo",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-PROG" in codes


def test_xref_job_invalid_in_batch_flow_raises_error() -> None:
    counts = _make_counts(batch_flows=1, jobs=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.batch_flows[0] = BatchFlowSemantic(
        id=logical_ids.batch_flow_ids[0],
        name="Flujo batch con job inválido",
        description="Flujo con job no asignado para test",
        job_id="JOB-999",
        step_program_ids=[logical_ids.all_program_ids[0]],
        frequency="DAILY",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-JOB" in codes


def test_xref_step_invalid_program_in_batch_flow_raises_error() -> None:
    counts = _make_counts(batch_flows=1, jobs=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.batch_flows[0] = BatchFlowSemantic(
        id=logical_ids.batch_flow_ids[0],
        name="Flujo batch con paso inválido",
        description="Flujo con programa de paso no asignado para test",
        job_id=logical_ids.job_ids[0],
        step_program_ids=["PGM-999"],
        frequency="DAILY",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-STEP" in codes


def test_xref_dialog_invalid_in_online_flow() -> None:
    counts = _make_counts(online_flows=1, bms=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.online_flows[0] = OnlineFlowSemantic(
        id=logical_ids.online_flow_ids[0],
        name="Flujo online con diálogo inválido",
        description="Flujo que referencia un programa de diálogo no asignado",
        dialog_program_id="PGM-999",
        bms_map_id=logical_ids.bms_ids[0],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-DIALOG" in codes


def test_xref_bms_invalid_in_online_flow() -> None:
    counts = _make_counts(online_flows=1, bms=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.online_flows[0] = OnlineFlowSemantic(
        id=logical_ids.online_flow_ids[0],
        name="Flujo online con BMS inválido",
        description="Flujo que referencia un mapa BMS no asignado por el sistema",
        dialog_program_id=logical_ids.all_program_ids[0],
        bms_map_id="BMS-999",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "XREF-BMS" in codes


# ---------------------------------------------------------------------------
# Rule quality
# ---------------------------------------------------------------------------


def test_vague_rule_description_is_warning() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.rules[0] = RuleSemantic(
        id=logical_ids.rule_ids[0],
        program_id=logical_ids.all_program_ids[0],
        paragraph="PARRAFO-VAGUE",
        name="Regla con descripción vaga genérica",
        description="validar al cliente correctamente según las normas vigentes aplicables",
        condition_expression="CAMPO > 0",
        action_description="Rechazar la operación si el campo no es válido",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    warns = {i.code for i in issues if i.severity == IssueSeverity.WARNING}
    assert "VAGUE-RULE" in warns


def test_short_description_is_warning() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    # 3 words < 4 (_MIN_DESC_WORDS) but >= 20 chars (RuleSemantic.description min_length)
    response.rules[0] = RuleSemantic(
        id=logical_ids.rule_ids[0],
        program_id=logical_ids.all_program_ids[0],
        paragraph="PARRAFO-SHORT",
        name="Regla con descripción muy corta",
        description="Valida-campo-dato. Ok-resultado.",
        condition_expression="CAMPO > 0",
        action_description="Rechazar la operación si el campo es inválido",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    warns = {i.code for i in issues if i.severity == IssueSeverity.WARNING}
    assert "SHORT-DESC" in warns


def test_good_rule_quality_no_quality_warnings() -> None:
    counts = _make_counts(rules=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    # Ya tiene descripciones buenas desde _valid_response
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    quality_warns = [
        i for i in issues if i.code in ("VAGUE-RULE", "SHORT-DESC")
    ]
    assert quality_warns == []


# ---------------------------------------------------------------------------
# Flows batch — IDs
# ---------------------------------------------------------------------------


def test_invented_batch_flow_id_raises_error() -> None:
    counts = _make_counts(batch_flows=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.batch_flows[0] = BatchFlowSemantic(
        id="BFL-999",
        name="Flujo inventado no asignado",
        description="Flujo con ID no preasignado",
        job_id=logical_ids.job_ids[0],
        step_program_ids=[logical_ids.all_program_ids[0]],
        frequency="DAILY",
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-BFL" in codes


def test_invented_online_flow_id_raises_error() -> None:
    counts = _make_counts(online_flows=1, bms=1)
    logical_ids = generate_logical_ids(counts)
    reg = RegulatoryCatalog()
    validator = BlueprintValidator()
    response = _valid_response(logical_ids)
    response.online_flows[0] = OnlineFlowSemantic(
        id="OFL-999",
        name="Flujo online inventado",
        description="Flujo online con ID no preasignado",
        dialog_program_id=logical_ids.all_program_ids[0],
        bms_map_id=logical_ids.bms_ids[0],
    )
    issues = validator.validate(response, logical_ids, reg, _EXTERNAL_PROGRAMS)
    codes = {i.code for i in issues if i.severity == IssueSeverity.ERROR}
    assert "INV-OFL" in codes
