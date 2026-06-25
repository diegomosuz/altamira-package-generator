"""Excepciones tipadas de la capa LLM de Altamira Gen."""


class LLMError(Exception):
    """Base de todos los errores LLM."""


class LLMConfigError(LLMError):
    """Configuración inválida o incompleta. No reintentable."""


class LLMAuthError(LLMError):
    """Error de autenticación: clave inválida o expirada. No reintentable."""


class LLMTimeoutError(LLMError):
    """La petición superó el timeout configurado. Reintentable."""


class LLMConnectionError(LLMError):
    """Error de red o resolución de nombres. Reintentable."""


class LLMHTTPError(LLMError):
    """Respuesta HTTP con código de estado inesperado."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class LLMInvalidJSONError(LLMError):
    """La respuesta no contiene JSON válido o es ambigua. No reintentable."""


class LLMSchemaError(LLMError):
    """El JSON no cumple el modelo Pydantic esperado. No reintentable."""
