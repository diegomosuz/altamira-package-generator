"""Factory de proveedores LLM según configuración activa."""

import logging

from altamira_gen.config import LLMProviderName, Settings, get_settings
from altamira_gen.llm.exceptions import LLMConfigError
from altamira_gen.llm.openai_provider import OpenAIProvider
from altamira_gen.llm.protocol import LLMProvider
from altamira_gen.llm.pwc_provider import PwcGatewayProvider

logger = logging.getLogger(__name__)


def create_provider(settings: Settings | None = None) -> LLMProvider:
    """Crea el proveedor LLM indicado por `settings.llm_provider`.

    Args:
        settings: Instancia de Settings. Si es None, se usa get_settings().

    Returns:
        Instancia del proveedor correspondiente.

    Raises:
        LLMConfigError: Si el proveedor solicitado no está soportado o su
            configuración está incompleta.
    """
    cfg = settings if settings is not None else get_settings()
    provider_name = cfg.llm_provider

    logger.debug("Creando proveedor LLM: %s", provider_name)

    if provider_name == LLMProviderName.openai:
        return OpenAIProvider(cfg)
    if provider_name == LLMProviderName.pwc_gateway:
        return PwcGatewayProvider(cfg)

    raise LLMConfigError(f"Proveedor LLM desconocido: {provider_name!r}")


def provider_status(settings: Settings | None = None) -> dict[str, object]:
    """Retorna un diccionario con el estado de configuración de cada proveedor.

    No realiza llamadas a las APIs. Solo evalúa si las variables de entorno
    necesarias están presentes.
    """
    from urllib.parse import urlparse

    cfg = settings if settings is not None else get_settings()

    def _sanitize(url: str) -> str:
        if not url:
            return "(no configurada)"
        try:
            p = urlparse(url)
            if p.scheme and p.netloc:
                return f"{p.scheme}://{p.netloc}"
        except Exception:  # noqa: BLE001
            pass
        return "(URL inválida)"

    openai_ready = bool(cfg.openai_api_key)
    pwc_ready = bool(cfg.pwc_genai_api_key and cfg.pwc_genai_base_url)

    return {
        "active": cfg.llm_provider.value,
        "timeout_seconds": cfg.llm_timeout_seconds,
        "max_retries": cfg.llm_max_retries,
        "openai": {
            "model": cfg.openai_model,
            "ready": openai_ready,
            "key_configured": openai_ready,
        },
        "pwc_gateway": {
            "model": cfg.pwc_genai_model,
            "base_url_sanitized": _sanitize(cfg.pwc_genai_base_url),
            "ready": pwc_ready,
            "key_configured": bool(cfg.pwc_genai_api_key),
            "url_configured": bool(cfg.pwc_genai_base_url),
        },
    }
