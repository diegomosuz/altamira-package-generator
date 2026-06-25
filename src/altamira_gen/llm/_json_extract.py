"""Extracción robusta de JSON desde texto plano o bloques Markdown."""

import json
import re
from typing import Any

from altamira_gen.llm.exceptions import LLMInvalidJSONError

# Captura el contenido dentro de un único bloque de código ```[json]...```
_MD_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?```", re.DOTALL)


def extract_json(text: str) -> Any:
    """Extrae un objeto JSON del texto.

    Acepta:
    - JSON puro que comience con ``{``.
    - Un único bloque Markdown ````json … ```` o ```` ``` … ``` ````.

    Rechaza:
    - Texto con múltiples bloques JSON.
    - Texto ambiguo que no comienza con ``{`` y no contiene un bloque Markdown.
    - JSON con sintaxis inválida dentro de un bloque Markdown.
    """
    text = text.strip()

    # Intento 1: JSON puro (empieza con '{')
    if text.startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMInvalidJSONError(
                f"El texto comienza con '{{' pero no es JSON válido: {exc}"
            ) from exc

    # Intento 2: Bloque de código Markdown
    matches = _MD_FENCE_RE.findall(text)
    if len(matches) > 1:
        raise LLMInvalidJSONError(
            f"La respuesta contiene {len(matches)} bloques JSON; se esperaba exactamente uno."
        )
    if len(matches) == 1:
        candidate = matches[0].strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            raise LLMInvalidJSONError(
                f"JSON dentro del bloque Markdown no es válido: {exc}"
            ) from exc

    raise LLMInvalidJSONError(
        f"No se encontró JSON válido en la respuesta. "
        f"Primeros 200 caracteres: {text[:200]!r}"
    )
