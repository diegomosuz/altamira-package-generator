"""Proveedor LLM usando la API oficial de OpenAI (SDK v2, Responses API)."""

import logging

import openai
from pydantic import BaseModel, ValidationError

from altamira_gen.config import Settings
from altamira_gen.llm._json_extract import extract_json
from altamira_gen.llm._retry import with_retry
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
    """Proveedor que usa la Responses API de OpenAI con salida estructurada Pydantic."""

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
        logger.debug(
            "OpenAI Responses API — modelo=%s temperatura=%.2f schema=%s",
            self._model,
            temperature,
            response_model.__name__,
        )
        try:
            response = self._client.responses.parse(
                model=self._model,
                instructions=system_prompt,
                input=user_prompt,
                text_format=response_model,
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

        # Intento 1: salida estructurada nativa del SDK
        if response.output_parsed is not None:
            logger.debug("Respuesta con salida estructurada nativa.")
            return response.output_parsed  # type: ignore[return-value]

        # Intento 2: extracción desde texto plano + validación Pydantic
        raw_text = response.output_text or ""
        logger.debug(
            "output_parsed=None; extrayendo JSON desde output_text (%d chars).", len(raw_text)
        )
        try:
            data = extract_json(raw_text)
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
