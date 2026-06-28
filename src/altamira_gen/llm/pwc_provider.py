"""Proveedor LLM usando el gateway PwC GenAI (API compatible con OpenAI /chat/completions).

Desarrollado por el equipo AI Factory Argentina de PwC.

El gateway expone un endpoint ``POST {base_url}/chat/completions`` compatible con la
especificación OpenAI Chat Completions. Usa autenticación Bearer con la clave configurada
en ``PWC_GENAI_API_KEY``.

El logging solo registra ``esquema://host`` de la URL (función ``_sanitize_url``), nunca
los paths ni los tokens Bearer, para evitar filtrar información de acceso al gateway en
archivos de log o sistemas de observabilidad.
"""

import logging
from urllib.parse import urlparse

import httpx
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


def _sanitize_url(url: str) -> str:
    """Retorna solo esquema y host de la URL para mostrar en logs sin rutas ni tokens."""
    if not url:
        return "(no configurada)"
    try:
        parsed = urlparse(url)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    except Exception:  # noqa: BLE001
        pass
    return "(URL inválida)"


class PwcGatewayProvider:
    """Proveedor que invoca POST {base_url}/chat/completions con autenticación Bearer.

    A diferencia de ``OpenAIProvider``, no usa el SDK de OpenAI sino ``httpx`` directo,
    porque el gateway PwC puede no aceptar todos los campos del SDK oficial.
    La validación de la respuesta se realiza localmente con Pydantic.
    """

    def __init__(self, settings: Settings) -> None:
        if not settings.pwc_genai_base_url:
            raise LLMConfigError(
                "PWC_GENAI_BASE_URL no está configurada. "
                "Definir la variable de entorno antes de usar PwcGatewayProvider."
            )
        if not settings.pwc_genai_api_key:
            raise LLMConfigError(
                "PWC_GENAI_API_KEY no está configurada. "
                "Definir la variable de entorno antes de usar PwcGatewayProvider."
            )
        self._base_url = settings.pwc_genai_base_url.rstrip("/")
        self._api_key = settings.pwc_genai_api_key
        self._model = settings.pwc_genai_model
        self._timeout = float(settings.llm_timeout_seconds)
        self._max_retries = settings.llm_max_retries
        logger.debug(
            "PwcGatewayProvider inicializado. URL=%s modelo=%s",
            _sanitize_url(self._base_url),
            self._model,
        )

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float = 0.0,
    ) -> BaseModel:
        """Envía los prompts al gateway PwC y retorna una instancia validada de `response_model`."""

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
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        endpoint = f"{self._base_url}/chat/completions"
        logger.debug(
            "PwC Gateway POST %s — modelo=%s schema=%s",
            _sanitize_url(self._base_url),
            self._model,
            response_model.__name__,
        )

        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError(f"Timeout al llamar al gateway PwC: {exc}") from exc
        except httpx.ConnectError as exc:
            raise LLMConnectionError(f"Error de conexión con el gateway PwC: {exc}") from exc
        except httpx.RequestError as exc:
            raise LLMConnectionError(f"Error de red con el gateway PwC: {exc}") from exc

        self._check_status(response)
        return self._parse_response(response, response_model)

    @staticmethod
    def _check_status(response: httpx.Response) -> None:
        code = response.status_code
        if code == 200:
            return
        if code == 401:
            raise LLMAuthError("Autenticación fallida con el gateway PwC (HTTP 401)")
        if code == 403:
            raise LLMAuthError("Acceso denegado por el gateway PwC (HTTP 403)")
        raise LLMHTTPError(f"Gateway PwC respondió HTTP {code}", code)

    @staticmethod
    def _parse_response(response: httpx.Response, response_model: type[BaseModel]) -> BaseModel:
        try:
            body = response.json()
        except Exception as exc:
            raise LLMInvalidJSONError(
                f"El gateway PwC devolvió un cuerpo que no es JSON válido: {exc}"
            ) from exc

        try:
            content: str = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMInvalidJSONError(
                f"Estructura de respuesta del gateway PwC inesperada: {exc}. "
                f"Campos disponibles: {list(body.keys()) if isinstance(body, dict) else type(body)}"
            ) from exc

        data = extract_json(content)
        try:
            return response_model.model_validate(data)
        except ValidationError as exc:
            raise LLMSchemaError(
                f"La respuesta del gateway PwC no cumple el schema {response_model.__name__}: {exc}"
            ) from exc

    def __repr__(self) -> str:
        return f"PwcGatewayProvider(url={_sanitize_url(self._base_url)!r}, model={self._model!r})"
