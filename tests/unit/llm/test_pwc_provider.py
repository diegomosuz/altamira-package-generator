"""Pruebas del PwcGatewayProvider con mocks httpx — sin llamadas reales."""

import logging
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel

from altamira_gen.config import Settings
from altamira_gen.llm.exceptions import (
    LLMAuthError,
    LLMConfigError,
    LLMConnectionError,
    LLMHTTPError,
    LLMInvalidJSONError,
    LLMSchemaError,
    LLMTimeoutError,
)
from altamira_gen.llm.pwc_provider import PwcGatewayProvider


class _SampleModel(BaseModel):
    answer: str
    confidence: float = 1.0


def _settings(**kwargs: str | int) -> Settings:
    defaults: dict[str, str | int] = {
        "llm_provider": "pwc_gateway",
        "pwc_genai_api_key": "test-api-key",
        "pwc_genai_base_url": "https://gateway.pwc.example.com/v1",
        "pwc_genai_model": "openai.gpt-4o-2024-11-20",
        "llm_timeout_seconds": 10,
        "llm_max_retries": 0,
    }
    defaults.update(kwargs)
    return Settings(_env_file=None, **defaults)  # type: ignore[call-arg, arg-type]


def _ok_response(content: str) -> MagicMock:
    """Construye un mock de httpx.Response con estructura OpenAI-compatible."""
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "choices": [{"message": {"content": content, "role": "assistant"}}]
    }
    return resp


def _make_provider_with_mock_http(
    settings: Settings | None = None,
) -> tuple[PwcGatewayProvider, MagicMock]:
    """Crea provider y retorna el mock del httpx.Client instanciado."""
    cfg = settings or _settings()
    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_client = MagicMock()
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        provider = PwcGatewayProvider(cfg)
    return provider, mock_client


# ---------------------------------------------------------------------------
# Constructor — validaciones de configuración
# ---------------------------------------------------------------------------


def test_missing_base_url_raises_config_error() -> None:
    cfg = _settings(pwc_genai_base_url="")
    with pytest.raises(LLMConfigError, match="PWC_GENAI_BASE_URL"):
        PwcGatewayProvider(cfg)


def test_missing_api_key_raises_config_error() -> None:
    cfg = _settings(pwc_genai_api_key="")
    with pytest.raises(LLMConfigError, match="PWC_GENAI_API_KEY"):
        PwcGatewayProvider(cfg)


# ---------------------------------------------------------------------------
# generate_json — éxito
# ---------------------------------------------------------------------------


def test_generate_json_success() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _ok_response('{"answer": "yes", "confidence": 0.9}')

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        result = provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            response_model=_SampleModel,
        )

    assert isinstance(result, _SampleModel)
    assert result.answer == "yes"
    assert result.confidence == pytest.approx(0.9)


def test_generate_json_posts_to_correct_endpoint() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _ok_response('{"answer": "ok"}')

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)

    call_args = mock_client.post.call_args
    endpoint = call_args.args[0] if call_args.args else call_args.kwargs.get("url", "")
    assert "/chat/completions" in endpoint


def test_generate_json_sends_bearer_auth() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _ok_response('{"answer": "ok"}')

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)

    call_kwargs = mock_client.post.call_args.kwargs
    headers = call_kwargs.get("headers", {})
    auth_header = headers.get("Authorization", "")
    assert auth_header.startswith("Bearer ")
    # No debe exponer la clave completa en logs/asserts, solo verificar el formato
    assert len(auth_header) > len("Bearer ")


def test_api_key_not_exposed_in_auth_value(caplog: pytest.LogCaptureFixture) -> None:
    cfg = _settings(pwc_genai_api_key="SUPER-SECRET-KEY-9876")
    provider, mock_client = _make_provider_with_mock_http(cfg)
    mock_client.post.return_value = _ok_response('{"answer": "safe"}')

    with caplog.at_level(logging.DEBUG, logger="altamira_gen"):
        with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
            mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
            mock_cls.return_value.__exit__ = MagicMock(return_value=False)
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)

    for record in caplog.records:
        assert "SUPER-SECRET-KEY-9876" not in record.message


# ---------------------------------------------------------------------------
# Extracción de JSON desde Markdown en content
# ---------------------------------------------------------------------------


def test_json_in_markdown_block_is_parsed() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    content = '```json\n{"answer": "md_ok", "confidence": 0.75}\n```'
    mock_client.post.return_value = _ok_response(content)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        result = provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SampleModel
        )

    assert result.answer == "md_ok"


def test_invalid_json_content_raises() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _ok_response("No es JSON para nada")

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMInvalidJSONError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


def test_schema_mismatch_raises() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    # Falta el campo requerido "answer"
    mock_client.post.return_value = _ok_response('{"wrong_field": "x"}')

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMSchemaError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


# ---------------------------------------------------------------------------
# Errores HTTP
# ---------------------------------------------------------------------------


def _make_http_mock(status_code: int) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    return resp


def test_http_401_raises_auth_error() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _make_http_mock(401)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMAuthError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


def test_http_403_raises_auth_error() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _make_http_mock(403)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMAuthError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


def test_http_429_raises_llm_http_error() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _make_http_mock(429)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMHTTPError) as exc_info:
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)
    assert exc_info.value.status_code == 429


def test_http_500_raises_llm_http_error() -> None:
    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.return_value = _make_http_mock(500)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMHTTPError) as exc_info:
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)
    assert exc_info.value.status_code == 500


# ---------------------------------------------------------------------------
# Errores de red
# ---------------------------------------------------------------------------


def test_timeout_raises_llm_timeout_error() -> None:
    import httpx as _httpx

    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.side_effect = _httpx.TimeoutException("timed out")

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMTimeoutError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


def test_connect_error_raises_llm_connection_error() -> None:
    import httpx as _httpx

    provider, mock_client = _make_provider_with_mock_http()
    mock_client.post.side_effect = _httpx.ConnectError("connection refused")

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMConnectionError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)


# ---------------------------------------------------------------------------
# Reintentos en HTTP 429 y 500
# ---------------------------------------------------------------------------


def test_retries_on_http_429_then_succeeds() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider_with_mock_http(cfg)

    responses = [
        _make_http_mock(429),
        _ok_response('{"answer": "retry_ok"}'),
    ]
    mock_client.post.side_effect = responses

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        result = provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SampleModel
        )

    assert result.answer == "retry_ok"
    assert mock_client.post.call_count == 2


def test_no_retry_on_http_401() -> None:
    cfg = _settings(llm_max_retries=3)
    provider, mock_client = _make_provider_with_mock_http(cfg)
    mock_client.post.return_value = _make_http_mock(401)

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(LLMAuthError):
            provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SampleModel)

    assert mock_client.post.call_count == 1


def test_retries_on_http_500_then_succeeds() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider_with_mock_http(cfg)

    responses = [
        _make_http_mock(500),
        _ok_response('{"answer": "after_500"}'),
    ]
    mock_client.post.side_effect = responses

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        result = provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SampleModel
        )

    assert result.answer == "after_500"


def test_retries_on_timeout_then_succeeds() -> None:
    import httpx as _httpx

    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider_with_mock_http(cfg)

    responses = [
        _httpx.TimeoutException("timeout"),
        _ok_response('{"answer": "after_timeout"}'),
    ]
    mock_client.post.side_effect = responses

    with patch("altamira_gen.llm.pwc_provider.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_cls.return_value.__exit__ = MagicMock(return_value=False)
        result = provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SampleModel
        )

    assert result.answer == "after_timeout"


# ---------------------------------------------------------------------------
# repr
# ---------------------------------------------------------------------------


def test_repr_shows_sanitized_url() -> None:
    provider, _ = _make_provider_with_mock_http()
    r = repr(provider)
    assert "PwcGatewayProvider" in r
    assert "gateway.pwc.example.com" in r
    # La clave nunca debe aparecer
    assert "test-api-key" not in r
