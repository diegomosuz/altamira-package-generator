"""Esquemas Pydantic para la respuesta semántica del LLM planner."""

from pydantic import BaseModel, Field

from altamira_gen.domain.blueprint import ProgramType


class SystemSemantic(BaseModel):
    """Contenido semántico que el LLM produce para un sistema preasignado."""

    id: str = Field(min_length=1, description="ID lógico preasignado (SYS-NNN).")
    functional_name: str = Field(min_length=3, max_length=80)
    purpose: str = Field(min_length=10)


class ProgramSemantic(BaseModel):
    """Contenido semántico que el LLM produce para un programa preasignado."""

    id: str = Field(min_length=1, description="ID lógico preasignado (PGM-NNN).")
    program_type: ProgramType
    functional_name: str = Field(min_length=3, max_length=80)
    purpose: str = Field(min_length=10)
    table_ids: list[str] = Field(default_factory=list)
    calls_external: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)


class TestCase(BaseModel):
    """Caso de prueba sintético para una regla de negocio."""

    input_condition: str = ""
    expected_result: str = ""
    description: str = ""


class RuleSemantic(BaseModel):
    """Contenido semántico que el LLM produce para una regla preasignada."""

    id: str = Field(min_length=1, description="ID de regla (RN-NNN).")
    program_id: str = Field(min_length=1)
    paragraph: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=5)
    description: str = Field(min_length=20)
    condition_expression: str = Field(min_length=5)
    condition_input_fields: list[str] = Field(default_factory=list)
    action_description: str = Field(min_length=10)
    action_error_code: str | None = None
    action_error_message: str | None = None
    regulation_id: str | None = None
    requires_table_parameter: bool = False
    requires_xml_validation: bool = False
    test_cases: list[TestCase] = Field(default_factory=list)


class ColumnSemantic(BaseModel):
    """Definición semántica de una columna DB2 producida por el LLM."""

    name: str = Field(min_length=1, max_length=30)
    db2_type: str = Field(min_length=1)
    length: int | None = Field(default=None, ge=1)
    scale: int | None = Field(default=None, ge=0)
    nullable: bool = True
    primary_key: bool = False
    description: str = ""


class TableSemantic(BaseModel):
    """Diseño semántico que el LLM produce para una tabla preasignada."""

    id: str = Field(min_length=1, description="ID lógico preasignado (TAB-NNN).")
    description: str = ""
    columns: list[ColumnSemantic] = Field(min_length=1)
    primary_keys: list[str] = Field(default_factory=list)


class BatchFlowSemantic(BaseModel):
    """Contenido semántico que el LLM produce para un flujo batch preasignado."""

    id: str = Field(min_length=1, description="ID lógico preasignado (BFL-NNN).")
    name: str = Field(min_length=3)
    description: str = ""
    job_id: str = Field(min_length=1)
    step_program_ids: list[str] = Field(default_factory=list)
    frequency: str = Field(default="DAILY")


class OnlineFlowSemantic(BaseModel):
    """Contenido semántico que el LLM produce para un flujo online preasignado."""

    id: str = Field(min_length=1, description="ID lógico preasignado (OFL-NNN).")
    name: str = Field(min_length=3)
    description: str = ""
    dialog_program_id: str = Field(min_length=1)
    bms_map_id: str | None = None


class PlannerResponse(BaseModel):
    """Respuesta completa del LLM planner — solo contenido semántico."""

    systems: list[SystemSemantic]
    programs: list[ProgramSemantic]
    rules: list[RuleSemantic]
    tables: list[TableSemantic]
    batch_flows: list[BatchFlowSemantic]
    online_flows: list[OnlineFlowSemantic]
