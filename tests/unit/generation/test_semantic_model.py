"""Pruebas unitarias del modelo semántico de programa."""

import pytest
from pydantic import ValidationError

from altamira_gen.generation.semantic_model import (
    LinkageVar,
    ParagraphSpec,
    ProgramSemanticModel,
    SqlStatement,
    WorkingStorageVar,
)


def _minimal_pgm(**kwargs) -> ProgramSemanticModel:
    defaults = {
        "program_id": "PGM-001",
        "physical_name": "PREP001",
        "program_type": "BATCH",
    }
    defaults.update(kwargs)
    return ProgramSemanticModel(**defaults)


# ---------------------------------------------------------------------------
# WorkingStorageVar
# ---------------------------------------------------------------------------


def test_ws_var_with_pic() -> None:
    v = WorkingStorageVar(level=5, name="WS-CAMPO", pic="X(10)", value="SPACES")
    assert v.level == 5
    assert v.pic == "X(10)"


def test_ws_var_without_pic() -> None:
    v = WorkingStorageVar(level=1, name="WS-GRUPO")
    assert v.pic is None


def test_ws_var_level_range() -> None:
    with pytest.raises(ValidationError):
        WorkingStorageVar(level=0, name="WS-X")
    with pytest.raises(ValidationError):
        WorkingStorageVar(level=100, name="WS-X")


# ---------------------------------------------------------------------------
# LinkageVar
# ---------------------------------------------------------------------------


def test_linkage_var_level_1_group() -> None:
    v = LinkageVar(level=1, name="LS-INPUT-AREA")
    assert v.pic is None
    assert v.level == 1


def test_linkage_var_with_pic() -> None:
    v = LinkageVar(level=5, name="LS-KEY", pic="X(10)")
    assert v.pic == "X(10)"


# ---------------------------------------------------------------------------
# SqlStatement
# ---------------------------------------------------------------------------


def test_sql_statement_defaults() -> None:
    s = SqlStatement(label="SQL-001", statement="SELECT 1 FROM SYSIBM.SYSDUMMY1")
    assert s.sql_type == "SELECT"
    assert s.host_vars == []


def test_sql_statement_with_host_vars() -> None:
    s = SqlStatement(
        label="SQL-002",
        statement="SELECT * FROM PRET001 WHERE ID = :WS-ID",
        host_vars=["WS-ID"],
        table_name="PRET001",
    )
    assert "WS-ID" in s.host_vars


# ---------------------------------------------------------------------------
# ParagraphSpec
# ---------------------------------------------------------------------------


def test_paragraph_defaults() -> None:
    p = ParagraphSpec(name="0000-INICIO")
    assert p.calls_internal == []
    assert p.sql_statements == []
    assert not p.error_handling


def test_paragraph_with_sql() -> None:
    sql = SqlStatement(label="SQL-001", statement="SELECT * FROM T")
    p = ParagraphSpec(name="1000-PROC", sql_statements=[sql])
    assert len(p.sql_statements) == 1


# ---------------------------------------------------------------------------
# ProgramSemanticModel
# ---------------------------------------------------------------------------


def test_minimal_program() -> None:
    pgm = _minimal_pgm()
    assert pgm.program_id == "PGM-001"
    assert pgm.physical_name == "PREP001"
    assert pgm.paragraphs == []


def test_physical_name_max_8_chars() -> None:
    pgm = _minimal_pgm(physical_name="ABCDEFGH")
    assert len(pgm.physical_name) == 8
    with pytest.raises(ValidationError):
        _minimal_pgm(physical_name="TOOLONGNAME")


def test_program_type_batch() -> None:
    pgm = _minimal_pgm(program_type="BATCH")
    assert pgm.program_type == "BATCH"


def test_program_type_subroutine() -> None:
    pgm = _minimal_pgm(program_type="SUBROUTINE")
    assert pgm.program_type == "SUBROUTINE"


def test_default_author() -> None:
    pgm = _minimal_pgm()
    assert pgm.author == "ALTAMIRA-GEN"


def test_target_loc_default_zero() -> None:
    pgm = _minimal_pgm()
    assert pgm.target_loc == 0


def test_target_cyclomatic_default_one() -> None:
    pgm = _minimal_pgm()
    assert pgm.target_cyclomatic == 1


def test_copybooks_default_empty() -> None:
    pgm = _minimal_pgm()
    assert pgm.copybooks == []


def test_dclgens_default_empty() -> None:
    pgm = _minimal_pgm()
    assert pgm.dclgens == []


def test_program_with_paragraphs() -> None:
    para = ParagraphSpec(name="0000-INICIO", logic_lines=["MOVE ZEROS TO WS-RC"])
    pgm = _minimal_pgm(paragraphs=[para])
    assert len(pgm.paragraphs) == 1
    assert pgm.paragraphs[0].name == "0000-INICIO"


def test_program_json_roundtrip() -> None:
    pgm = _minimal_pgm()
    data = pgm.model_dump_json()
    restored = ProgramSemanticModel.model_validate_json(data)
    assert restored.program_id == pgm.program_id
    assert restored.physical_name == pgm.physical_name


def test_program_missing_required_fields() -> None:
    with pytest.raises(ValidationError):
        ProgramSemanticModel(physical_name="PREP001", program_type="BATCH")  # type: ignore[call-arg]
