"""Capa de proveedores LLM de Altamira Gen."""

from altamira_gen.llm.exceptions import (
    LLMAuthError,
    LLMConfigError,
    LLMConnectionError,
    LLMError,
    LLMHTTPError,
    LLMInvalidJSONError,
    LLMSchemaError,
    LLMTimeoutError,
)
from altamira_gen.llm.factory import create_provider, provider_status
from altamira_gen.llm.fake_provider import FakeLLMProvider
from altamira_gen.llm.openai_provider import OpenAIProvider
from altamira_gen.llm.protocol import LLMProvider
from altamira_gen.llm.pwc_provider import PwcGatewayProvider

__all__ = [
    "LLMProvider",
    "OpenAIProvider",
    "PwcGatewayProvider",
    "FakeLLMProvider",
    "create_provider",
    "provider_status",
    "LLMError",
    "LLMConfigError",
    "LLMAuthError",
    "LLMTimeoutError",
    "LLMConnectionError",
    "LLMHTTPError",
    "LLMInvalidJSONError",
    "LLMSchemaError",
]
