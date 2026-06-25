"""Pruebas de extracción de JSON desde texto plano y bloques Markdown."""

import pytest

from altamira_gen.llm._json_extract import extract_json
from altamira_gen.llm.exceptions import LLMInvalidJSONError

# ---------------------------------------------------------------------------
# JSON puro
# ---------------------------------------------------------------------------


def test_pure_json_simple() -> None:
    result = extract_json('{"key": "value"}')
    assert result == {"key": "value"}


def test_pure_json_nested() -> None:
    result = extract_json('{"outer": {"inner": 42}}')
    assert result == {"outer": {"inner": 42}}


def test_pure_json_with_array() -> None:
    result = extract_json('{"items": [1, 2, 3]}')
    assert result == {"items": [1, 2, 3]}


def test_pure_json_with_whitespace() -> None:
    result = extract_json('  \n{"spaced": true}\n  ')
    assert result == {"spaced": True}


def test_pure_json_invalid_syntax_raises() -> None:
    with pytest.raises(LLMInvalidJSONError, match="no es JSON válido"):
        extract_json('{"bad": }')


# ---------------------------------------------------------------------------
# Bloques Markdown
# ---------------------------------------------------------------------------


def test_markdown_json_block() -> None:
    text = '```json\n{"result": "ok"}\n```'
    result = extract_json(text)
    assert result == {"result": "ok"}


def test_markdown_plain_fence_block() -> None:
    text = '```\n{"result": "ok"}\n```'
    result = extract_json(text)
    assert result == {"result": "ok"}


def test_markdown_block_with_preamble() -> None:
    text = "Aquí está el resultado:\n```json\n{\"x\": 1}\n```"
    result = extract_json(text)
    assert result == {"x": 1}


def test_markdown_block_nested_json() -> None:
    text = '```json\n{"a": {"b": "c"}}\n```'
    result = extract_json(text)
    assert result == {"a": {"b": "c"}}


def test_markdown_invalid_json_in_block_raises() -> None:
    text = "```json\n{invalid json}\n```"
    with pytest.raises(LLMInvalidJSONError, match="Markdown"):
        extract_json(text)


def test_multiple_markdown_blocks_raises() -> None:
    text = '```json\n{"a": 1}\n```\n```json\n{"b": 2}\n```'
    with pytest.raises(LLMInvalidJSONError, match="múltiples|bloques"):
        extract_json(text)


# ---------------------------------------------------------------------------
# Sin JSON: debe lanzar error
# ---------------------------------------------------------------------------


def test_plain_text_no_json_raises() -> None:
    with pytest.raises(LLMInvalidJSONError, match="No se encontró"):
        extract_json("Solo texto sin JSON aquí.")


def test_empty_string_raises() -> None:
    with pytest.raises(LLMInvalidJSONError):
        extract_json("")


def test_whitespace_only_raises() -> None:
    with pytest.raises(LLMInvalidJSONError):
        extract_json("   \n   ")


def test_ambiguous_text_before_json_raises() -> None:
    # Texto que NO empieza con { y NO tiene bloque Markdown → ambiguo → error
    with pytest.raises(LLMInvalidJSONError):
        extract_json('Aquí va tu JSON: {"key": "value"}')
