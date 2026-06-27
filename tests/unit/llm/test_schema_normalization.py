"""Pruebas de normalize_openai_strict_schema y compatibilidad de esquemas con OpenAI."""

from typing import Any

import pytest

from altamira_gen.llm._schema import normalize_openai_strict_schema
from altamira_gen.planning.llm_schemas import PlannerResponse, RuleSemantic
from altamira_gen.repair.semantic import SemanticRepairResponse

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _assert_strict(node: dict[str, Any]) -> None:
    """Valida recursivamente que cada objeto cumple el contrato strict de OpenAI."""
    if "properties" in node:
        props = set(node["properties"].keys())
        req = set(node.get("required", []))
        assert props == req, f"required={req} != properties.keys()={props} en nodo {node}"
        assert node.get("additionalProperties") is False, (
            f"additionalProperties debe ser False, es {node.get('additionalProperties')!r}"
        )
        for prop_schema in node["properties"].values():
            if isinstance(prop_schema, dict):
                _assert_strict(prop_schema)

    for key in ("anyOf", "oneOf", "allOf"):
        for sub in node.get(key, []):
            if isinstance(sub, dict):
                _assert_strict(sub)

    for def_schema in node.get("$defs", {}).values():
        _assert_strict(def_schema)

    if "items" in node and isinstance(node["items"], dict):
        _assert_strict(node["items"])


# ---------------------------------------------------------------------------
# normalize_openai_strict_schema — comportamiento unitario
# ---------------------------------------------------------------------------


def test_simple_object_gets_required_and_no_additional() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
    }
    result = normalize_openai_strict_schema(schema)
    assert result["additionalProperties"] is False
    assert set(result["required"]) == {"name", "age"}


def test_nested_object_normalized_recursively() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "inner": {
                "type": "object",
                "properties": {"x": {"type": "integer"}},
            }
        },
    }
    result = normalize_openai_strict_schema(schema)
    inner = result["properties"]["inner"]
    assert inner["additionalProperties"] is False
    assert inner["required"] == ["x"]


def test_defs_normalized() -> None:
    schema: dict[str, Any] = {
        "$defs": {
            "Item": {
                "type": "object",
                "properties": {"value": {"type": "string"}},
            }
        },
        "type": "object",
        "properties": {"items": {"$ref": "#/$defs/Item"}},
    }
    result = normalize_openai_strict_schema(schema)
    assert result["$defs"]["Item"]["additionalProperties"] is False
    assert result["$defs"]["Item"]["required"] == ["value"]


def test_array_items_normalized() -> None:
    schema: dict[str, Any] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
        },
    }
    result = normalize_openai_strict_schema(schema)
    _assert_strict(result)


def test_any_of_normalized() -> None:
    schema: dict[str, Any] = {
        "anyOf": [
            {
                "type": "object",
                "properties": {"a": {"type": "string"}},
            },
            {"type": "null"},
        ]
    }
    result = normalize_openai_strict_schema(schema)
    _assert_strict(result)


def test_default_removed_from_object() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"x": {"type": "string"}},
        "default": {"x": "hello"},
    }
    result = normalize_openai_strict_schema(schema)
    assert "default" not in result


def test_original_schema_not_mutated() -> None:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"n": {"type": "integer"}},
    }
    original_keys = set(schema.keys())
    normalize_openai_strict_schema(schema)
    assert set(schema.keys()) == original_keys
    assert "additionalProperties" not in schema


def test_schema_without_properties_unchanged() -> None:
    schema: dict[str, Any] = {"type": "string", "minLength": 1}
    result = normalize_openai_strict_schema(schema)
    assert result == schema


# ---------------------------------------------------------------------------
# Modelos de producción — cumplimiento strict con OpenAI
# ---------------------------------------------------------------------------


def test_planner_response_schema_strict_compliant() -> None:
    """PlannerResponse (enviado a OpenAI) debe cumplir strict mode tras normalización."""
    schema = PlannerResponse.model_json_schema()
    normalized = normalize_openai_strict_schema(schema)
    _assert_strict(normalized)


def test_semantic_repair_response_schema_strict_compliant() -> None:
    """SemanticRepairResponse también debe cumplir strict mode."""
    schema = SemanticRepairResponse.model_json_schema()
    normalized = normalize_openai_strict_schema(schema)
    _assert_strict(normalized)


def test_rule_semantic_test_cases_is_typed_model() -> None:
    """test_cases debe ser list[TestCase], no list[dict] con additionalProperties tipados."""
    schema = RuleSemantic.model_json_schema()
    normalized = normalize_openai_strict_schema(schema)
    _assert_strict(normalized)


def test_rule_semantic_no_bare_dict_in_schema() -> None:
    """
    El schema de RuleSemantic no debe contener ningún objeto con additionalProperties
    que sea un dict (tipo), ya que OpenAI strict mode solo acepta additionalProperties: false.
    """

    def _check_no_dict_additional_props(node: dict[str, Any], path: str = "") -> None:
        additional = node.get("additionalProperties")
        if isinstance(additional, dict):
            pytest.fail(
                f"additionalProperties es un dict en '{path}': {additional}. "
                "Reemplazar list[dict[str,str]] con un modelo Pydantic tipado."
            )
        for key in ("anyOf", "oneOf", "allOf"):
            for i, sub in enumerate(node.get(key, [])):
                if isinstance(sub, dict):
                    _check_no_dict_additional_props(sub, f"{path}.{key}[{i}]")
        for def_name, def_schema in node.get("$defs", {}).items():
            _check_no_dict_additional_props(def_schema, f"{path}.$defs.{def_name}")
        if "items" in node and isinstance(node["items"], dict):
            _check_no_dict_additional_props(node["items"], f"{path}.items")
        for prop_name, prop_schema in node.get("properties", {}).items():
            if isinstance(prop_schema, dict):
                _check_no_dict_additional_props(prop_schema, f"{path}.{prop_name}")

    schema = RuleSemantic.model_json_schema()
    _check_no_dict_additional_props(schema)
