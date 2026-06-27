"""Normalización de JSON Schema para OpenAI Structured Outputs strict mode."""

import copy
from typing import Any


def normalize_openai_strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """
    Normaliza recursivamente un JSON Schema de Pydantic para OpenAI Structured Outputs.

    OpenAI strict mode requiere que cada objeto con ``properties`` tenga:
    - ``additionalProperties: false``
    - ``required`` igual a exactamente todas las claves de ``properties``

    También elimina ``default`` en nodos de objeto (no soportado por OpenAI strict mode).
    """
    schema = copy.deepcopy(schema)
    _normalize_node(schema)
    return schema


def _normalize_node(node: dict[str, Any]) -> None:
    """Normaliza un nodo JSON Schema en su lugar (mutación in-place)."""
    # Definiciones referenciadas ($defs)
    for def_schema in node.get("$defs", {}).values():
        _normalize_node(def_schema)

    # Uniones: anyOf / oneOf / allOf
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in node.get(key, []):
            if isinstance(sub, dict):
                _normalize_node(sub)

    # Ítems de array
    items = node.get("items")
    if isinstance(items, dict):
        _normalize_node(items)

    # Objeto con propiedades conocidas → normalizar para strict mode
    if "properties" in node:
        props: dict[str, Any] = node["properties"]
        for prop_schema in props.values():
            if isinstance(prop_schema, dict):
                _normalize_node(prop_schema)
        node["additionalProperties"] = False
        node["required"] = list(props.keys())
        node.pop("default", None)
