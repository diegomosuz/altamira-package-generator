"""Pruebas unitarias para CyclomaticExpander."""

from altamira_gen.expansion.cyclomatic_expander import CyclomaticExpander
from altamira_gen.generation.semantic_model import ParagraphSpec, ProgramSemanticModel
from altamira_gen.metrics.cyclomatic_analyzer import cyclomatic
from altamira_gen.renderers.cobol_renderer import render_cobol


def _model() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="TSTP001",
        program_type="BATCH",
        paragraphs=[ParagraphSpec(name="0000-INICIO")],
    )


def test_no_expansion_when_at_target():
    model = _model()
    before = len(model.paragraphs[0].logic_lines)
    CyclomaticExpander().expand(model, current_cyclomatic=5, target_min=5)
    assert len(model.paragraphs[0].logic_lines) == before


def test_adds_if_blocks():
    model = _model()
    CyclomaticExpander().expand(model, current_cyclomatic=1, target_min=3)
    # Debe haber al menos 2 IF → 2 WS-CYC vars y 6 logic_lines (3 por IF)
    ws_cyc = [v for v in model.working_storage if v.name.startswith("WS-CYC-")]
    assert len(ws_cyc) == 2


def test_added_if_detectable_by_analyzer(tmp_path):
    model = _model()
    CyclomaticExpander().expand(model, current_cyclomatic=1, target_min=4)

    cbl_path = tmp_path / "TSTP001.cbl"
    render_cobol(model, cbl_path)
    lines = cbl_path.read_text(encoding="utf-8").splitlines()
    result = cyclomatic(lines)
    # Debe haber incrementado la ciclomática
    assert result >= 4


def test_ws_vars_have_level_10():
    model = _model()
    CyclomaticExpander().expand(model, current_cyclomatic=1, target_min=3)
    cyc_vars = [v for v in model.working_storage if v.name.startswith("WS-CYC-")]
    for v in cyc_vars:
        assert v.level == 10
