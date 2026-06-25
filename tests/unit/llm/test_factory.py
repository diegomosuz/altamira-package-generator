"""Pruebas de la factory de proveedores LLM."""

from unittest.mock import patch

import pytest

from altamira_gen.config import Settings
from altamira_gen.llm.exceptions import LLMConfigError
from altamira_gen.llm.factory import create_provider, provider_status
from altamira_gen.llm.openai_provider import OpenAIProvider
from altamira_gen.llm.protocol import LLMProvider
from altamira_gen.llm.pwc_provider import PwcGatewayProvider


def _settings(**overrides: str | int) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        **overrides,  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------------------
# Selección de proveedor
# ---------------------------------------------------------------------------


def test_create_openai_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    settings = _settings(llm_provider="openai", openai_api_key="sk-test-key")
    with patch("altamira_gen.llm.openai_provider.openai.OpenAI"):
        provider = create_provider(settings)
    assert isinstance(provider, OpenAIProvider)
    assert isinstance(provider, LLMProvider)


def test_create_pwc_gateway_provider() -> None:
    settings = _settings(
        llm_provider="pwc_gateway",
        pwc_genai_api_key="test-key",
        pwc_genai_base_url="https://gateway.example.com",
    )
    provider = create_provider(settings)
    assert isinstance(provider, PwcGatewayProvider)
    assert isinstance(provider, LLMProvider)


def test_create_provider_uses_get_settings_when_none() -> None:
    """Sin settings explícitos, se usa get_settings()."""
    fake_settings = _settings(llm_provider="openai", openai_api_key="sk-x")
    with patch("altamira_gen.llm.factory.get_settings", return_value=fake_settings), patch(
        "altamira_gen.llm.openai_provider.openai.OpenAI"
    ):
        provider = create_provider()
    assert isinstance(provider, OpenAIProvider)


# ---------------------------------------------------------------------------
# Configuración inválida
# ---------------------------------------------------------------------------


def test_openai_missing_api_key_raises_config_error() -> None:
    settings = _settings(llm_provider="openai", openai_api_key="")
    with pytest.raises(LLMConfigError, match="OPENAI_API_KEY"):
        create_provider(settings)


def test_pwc_missing_base_url_raises_config_error() -> None:
    settings = _settings(
        llm_provider="pwc_gateway",
        pwc_genai_api_key="key",
        pwc_genai_base_url="",
    )
    with pytest.raises(LLMConfigError, match="PWC_GENAI_BASE_URL"):
        create_provider(settings)


def test_pwc_missing_api_key_raises_config_error() -> None:
    settings = _settings(
        llm_provider="pwc_gateway",
        pwc_genai_api_key="",
        pwc_genai_base_url="https://gateway.example.com",
    )
    with pytest.raises(LLMConfigError, match="PWC_GENAI_API_KEY"):
        create_provider(settings)


# ---------------------------------------------------------------------------
# provider_status
# ---------------------------------------------------------------------------


def test_provider_status_openai_ready() -> None:
    settings = _settings(openai_api_key="sk-test", llm_provider="openai")
    status = provider_status(settings)
    assert status["active"] == "openai"
    oai = status["openai"]
    assert isinstance(oai, dict)
    assert oai["ready"] is True
    assert oai["key_configured"] is True


def test_provider_status_openai_not_ready() -> None:
    settings = _settings(openai_api_key="", llm_provider="openai")
    status = provider_status(settings)
    oai = status["openai"]
    assert isinstance(oai, dict)
    assert oai["ready"] is False


def test_provider_status_pwc_ready() -> None:
    settings = _settings(
        llm_provider="pwc_gateway",
        pwc_genai_api_key="key",
        pwc_genai_base_url="https://host.example.com/v1",
    )
    status = provider_status(settings)
    pwc = status["pwc_gateway"]
    assert isinstance(pwc, dict)
    assert pwc["ready"] is True
    assert pwc["base_url_sanitized"] == "https://host.example.com"


def test_provider_status_pwc_not_ready_missing_url() -> None:
    settings = _settings(
        llm_provider="pwc_gateway",
        pwc_genai_api_key="key",
        pwc_genai_base_url="",
    )
    status = provider_status(settings)
    pwc = status["pwc_gateway"]
    assert isinstance(pwc, dict)
    assert pwc["ready"] is False
    assert pwc["base_url_sanitized"] == "(no configurada)"


def test_provider_status_no_api_calls() -> None:
    """provider_status no debe realizar llamadas HTTP."""
    settings = _settings(openai_api_key="sk-x")
    with patch("altamira_gen.llm.openai_provider.openai.OpenAI") as mock_oai:
        provider_status(settings)
    mock_oai.assert_not_called()
