"""Modelo semántico intermedio de un programa COBOL."""

from pydantic import BaseModel, Field


class WorkingStorageVar(BaseModel):
    """Variable en WORKING-STORAGE."""

    level: int = Field(ge=1, le=99)
    name: str = Field(min_length=1)
    pic: str | None = None
    value: str | None = None
    comment: str = ""


class LinkageVar(BaseModel):
    """Variable en LINKAGE SECTION."""

    level: int = Field(ge=1, le=99)
    name: str = Field(min_length=1)
    pic: str | None = None
    comment: str = ""


class SqlStatement(BaseModel):
    """Sentencia SQL embebida."""

    label: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    host_vars: list[str] = Field(default_factory=list)
    table_name: str = ""
    sql_type: str = Field(default="SELECT", description="SELECT|INSERT|UPDATE|DELETE|CALL")


class ParagraphSpec(BaseModel):
    """Especificación de un párrafo COBOL."""

    name: str = Field(min_length=1)
    description: str = ""
    calls_internal: list[str] = Field(default_factory=list)
    calls_external: list[str] = Field(default_factory=list)
    sql_statements: list[SqlStatement] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    logic_lines: list[str] = Field(default_factory=list)
    error_handling: bool = False


class ProgramSemanticModel(BaseModel):
    """Representación semántica intermedia de un programa COBOL.

    No contiene código COBOL. Es la entrada del renderer Jinja2.
    """

    program_id: str = Field(min_length=1)
    physical_name: str = Field(min_length=1, max_length=8)
    program_type: str = Field(description="BATCH|ONLINE|SUBROUTINE")
    description: str = ""
    author: str = "ALTAMIRA-GEN"

    working_storage: list[WorkingStorageVar] = Field(default_factory=list)
    linkage_section: list[LinkageVar] = Field(default_factory=list)
    copybooks: list[str] = Field(default_factory=list, description="Nombres físicos")
    dclgens: list[str] = Field(default_factory=list, description="Nombres físicos DCLGEN")

    paragraphs: list[ParagraphSpec] = Field(default_factory=list)

    target_loc: int = Field(ge=0, default=0)
    target_cyclomatic: int = Field(ge=1, default=1)
    target_coupling: int = Field(ge=0, default=0)

    calls_external: list[str] = Field(default_factory=list)
    tables_accessed: list[str] = Field(
        default_factory=list, description="Nombres físicos de tablas"
    )
