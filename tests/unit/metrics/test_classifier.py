"""Pruebas unitarias para classifier."""

import pytest

from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.metrics.classifier import (
    classify_and_score,
    classify_program_by_loc,
    system_classification,
)

# ---------------------------------------------------------------------------
# classify_program_by_loc
# ---------------------------------------------------------------------------


def test_classify_program_baja_low():
    assert classify_program_by_loc(0) == ComplexityLevel.BAJA


def test_classify_program_baja_upper():
    assert classify_program_by_loc(1999) == ComplexityLevel.BAJA


def test_classify_program_media():
    assert classify_program_by_loc(2000) == ComplexityLevel.MEDIA


def test_classify_program_alta():
    assert classify_program_by_loc(4000) == ComplexityLevel.ALTA


def test_classify_program_muy_alta():
    assert classify_program_by_loc(8000) == ComplexityLevel.MUY_ALTA


def test_classify_program_muy_alta_large():
    assert classify_program_by_loc(30000) == ComplexityLevel.MUY_ALTA


# ---------------------------------------------------------------------------
# system_classification (regla del máximo)
# ---------------------------------------------------------------------------


def test_system_all_baja():
    result = system_classification([ComplexityLevel.BAJA, ComplexityLevel.BAJA])
    assert result == ComplexityLevel.BAJA


def test_system_one_alta():
    result = system_classification([
        ComplexityLevel.BAJA, ComplexityLevel.MEDIA, ComplexityLevel.ALTA
    ])
    assert result == ComplexityLevel.ALTA


def test_system_one_muy_alta():
    result = system_classification([
        ComplexityLevel.ALTA, ComplexityLevel.MUY_ALTA, ComplexityLevel.MEDIA
    ])
    assert result == ComplexityLevel.MUY_ALTA


def test_system_empty_returns_baja():
    assert system_classification([]) == ComplexityLevel.BAJA


# ---------------------------------------------------------------------------
# classify_and_score
# ---------------------------------------------------------------------------


def test_score_baja_low():
    level, score = classify_and_score(0)
    assert level == ComplexityLevel.BAJA
    assert 1.0 <= score <= 20.0


def test_score_baja_max():
    level, score = classify_and_score(14045)
    assert level == ComplexityLevel.BAJA
    assert score == pytest.approx(20.0, abs=0.2)


def test_score_media_min():
    level, score = classify_and_score(14046)
    assert level == ComplexityLevel.MEDIA
    assert 21.0 <= score <= 40.0


def test_score_alta_min():
    level, score = classify_and_score(54848)
    assert level == ComplexityLevel.ALTA
    assert 41.0 <= score <= 60.0


def test_score_muy_alta():
    level, score = classify_and_score(600000)
    assert level == ComplexityLevel.MUY_ALTA
    assert score == 100.0


def test_score_very_large_capped():
    level, score = classify_and_score(10_000_000)
    assert level == ComplexityLevel.MUY_ALTA
    assert score == 100.0
