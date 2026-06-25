"""Pruebas unitarias para LocExpander."""

from altamira_gen.expansion.loc_expander import LocExpander
from altamira_gen.generation.semantic_model import ParagraphSpec, ProgramSemanticModel


def _model() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="TSTP001",
        program_type="BATCH",
        paragraphs=[
            ParagraphSpec(name="0000-INICIO"),
            ParagraphSpec(name="9000-FIN", error_handling=True),
        ],
    )


def test_no_expansion_when_at_target():
    model = _model()
    original_ws_count = len(model.working_storage)
    LocExpander().expand(model, current_loc=500, target_min=500)
    assert len(model.working_storage) == original_ws_count


def test_no_expansion_when_above_target():
    model = _model()
    original_ws_count = len(model.working_storage)
    LocExpander().expand(model, current_loc=600, target_min=500)
    assert len(model.working_storage) == original_ws_count


def test_adds_ws_vars_when_below():
    model = _model()
    LocExpander().expand(model, current_loc=0, target_min=10)
    ws_exp = [v for v in model.working_storage if v.name.startswith("WS-EXP-")]
    assert len(ws_exp) > 0


def test_adds_logic_lines_to_paragraphs():
    model = _model()
    LocExpander().expand(model, current_loc=0, target_min=10)
    total_lines = sum(len(p.logic_lines) for p in model.paragraphs)
    assert total_lines > 0


def test_expansion_uses_non_error_paragraphs():
    model = _model()
    LocExpander().expand(model, current_loc=0, target_min=6)
    # Error-handling paragraph should remain empty
    error_para = next(p for p in model.paragraphs if p.error_handling)
    assert len(error_para.logic_lines) == 0


def test_added_ws_vars_have_correct_level():
    model = _model()
    LocExpander().expand(model, current_loc=0, target_min=4)
    exp_vars = [v for v in model.working_storage if v.name.startswith("WS-EXP-")]
    for v in exp_vars:
        assert v.level == 10


def test_idempotent_naming_across_calls():
    model = _model()
    expander = LocExpander()
    expander.expand(model, current_loc=0, target_min=4)
    expander.expand(model, current_loc=4, target_min=8)
    names = [v.name for v in model.working_storage if v.name.startswith("WS-EXP-")]
    assert len(names) == len(set(names)), "No debe haber duplicados de nombre"
