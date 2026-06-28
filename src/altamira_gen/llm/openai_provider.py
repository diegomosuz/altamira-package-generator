"""Proveedor LLM usando la Chat Completions API de OpenAI con JSON Schema normalizado.

Desarrollado por el equipo AI Factory Argentina de PwC.

Usa ``chat.completions.create()`` con ``response_format.type="json_schema"`` y
``strict=True``, en lugar de la Responses API (``client.responses.parse()``), porque:
- Permite controlar el schema JSON completo antes de enviarlo, lo que es necesario para
  aplicar ``normalize_openai_strict_schema()`` y corregir las incompatibilidades de Pydantic
  con el strict mode de OpenAI Structured Outputs.
- La Responses API no expone ese punto de intervención de forma limpia.

No se registran payloads completos en logs para evitar filtrar datos semánticos generados
que podrían considerarse sensibles en el contexto de un banco.
"""

import logging
from typing import Any

import openai
from pydantic import BaseModel, ValidationError

from altamira_gen.config import Settings
from altamira_gen.llm._json_extract import extract_json
from altamira_gen.llm._retry import with_retry
from altamira_gen.llm._schema import normalize_openai_strict_schema
from altamira_gen.llm.exceptions import (
    LLMAuthError,
    LLMConfigError,
    LLMConnectionError,
    LLMHTTPError,
    LLMInvalidJSONError,
    LLMSchemaError,
    LLMTimeoutError,
)

logger = logging.getLogger(__name__)


class OpenAIProvider:
    """Proveedor que usa Chat Completions API de OpenAI con Structured Outputs (strict mode).

    El schema se normaliza antes de cada llamada con ``normalize_openai_strict_schema``
    para garantizar que ``additionalProperties: false`` y ``required`` completo estén
    presentes en todos los objetos anidados, como exige el modo estricto de OpenAI.

    El cliente SDK se configura con ``max_retries=0`` porque los reintentos los gestiona
    ``with_retry`` del módulo ``_retry``, que distingue errores transitorios de permanentes.
    """

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise LLMConfigError(
                "OPENAI_API_KEY no está configurada. "
                "Definir la variable de entorno antes de usar OpenAIProvider."
            )
        self._model = settings.openai_model
        self._max_retries = settings.llm_max_retries
        # max_retries=0: los reintentos los gestiona with_retry, no el SDK.
        self._client = openai.OpenAI(
            api_key=settings.openai_api_key,
            timeout=float(settings.llm_timeout_seconds),
            max_retries=0,
        )
        logger.debug("OpenAIProvider inicializado. Modelo: %s", self._model)

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float = 0.0,
    ) -> BaseModel:
        """Envía los prompts a OpenAI y retorna una instancia validada de `response_model`."""

        def _call() -> BaseModel:
            return self._call_once(system_prompt, user_prompt, response_model, temperature)

        return with_retry(_call, self._max_retries)

    def _call_once(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float,
    ) -> BaseModel:
        schema = response_model.model_json_schema()
        normalized: dict[str, Any] = normalize_openai_strict_schema(schema)

        logger.debug(
            "OpenAI Chat Completions — modelo=%s temperatura=%.2f schema=%s",
            self._model,
            temperature,
            response_model.__name__,
        )
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={  # type: ignore[arg-type]
                    "type": "json_schema",
                    "json_schema": {
                        "name": response_model.__name__,
                        "strict": True,
                        "schema": normalized,
                    },
                },
                temperature=temperature,
            )
        except openai.APITimeoutError as exc:
            raise LLMTimeoutError(f"Timeout al llamar OpenAI: {exc}") from exc
        except openai.APIConnectionError as exc:
            raise LLMConnectionError(f"Error de conexión con OpenAI: {exc}") from exc
        except openai.AuthenticationError as exc:
            raise LLMAuthError("Autenticación fallida con OpenAI (HTTP 401)") from exc
        except openai.RateLimitError as exc:
            raise LLMHTTPError("Rate limit de OpenAI (HTTP 429)", 429) from exc
        except openai.BadRequestError as exc:
            raise LLMHTTPError(f"Petición inválida a OpenAI (HTTP 400): {exc}", 400) from exc
        except openai.APIStatusError as exc:
            raise LLMHTTPError(
                f"Error HTTP {exc.status_code} de OpenAI", exc.status_code
            ) from exc

        content = response.choices[0].message.content or ""
        logger.debug("Respuesta recibida (%d chars).", len(content))
        try:
            data = extract_json(content)
        except LLMInvalidJSONError:
            raise
        try:
            return response_model.model_validate(data)
        except ValidationError as exc:
            raise LLMSchemaError(
                f"La respuesta de OpenAI no cumple el schema {response_model.__name__}: {exc}"
            ) from exc

    def __repr__(self) -> str:
        return f"OpenAIProvider(model={self._model!r})"
