"""Pruebas del OpenAIProvider con mocks — sin llamadas reales a OpenAI."""

import logging
from unittest.mock import MagicMock, patch

import openai
import pytest
from pydantic import BaseModel

from altamira_gen.config import Settings
from altamira_gen.llm.exceptions import (
    LLMAuthError,
    LLMConfigError,
    LLMConnectionError,
    LLMHTTPError,
    LLMSchemaError,
    LLMTimeoutError,
)
from altamira_gen.llm.openai_provider import OpenAIProvider


class _SimpleModel(BaseModel):
    result: str
    score: int = 0


def _settings(**kwargs: str | int) -> Settings:
    defaults: dict[str, str | int] = {
        "openai_api_key": "sk-test-key",
        "openai_model": "gpt-4o",
        "llm_timeout_seconds": 10,
        "llm_max_retries": 0,
    }
    defaults.update(kwargs)
    return Settings(_env_file=None, **defaults)  # type: ignore[call-arg, arg-type]


def _make_provider(settings: Settings | None = None) -> tuple[OpenAIProvider, MagicMock]:
    """Crea un OpenAIProvider con el cliente openai mockeado."""
    cfg = settings or _settings()
    with patch("altamira_gen.llm.openai_provider.openai.OpenAI") as mock_cls:
        mock_client = MagicMock()
        mock_cls.return_value = mock_client
        provider = OpenAIProvider(cfg)
        return provider, mock_client


# ---------------------------------------------------------------------------
# Constructor
# ---------------------------------------------------------------------------


def test_missing_api_key_raises_config_error() -> None:
    cfg = _settings(openai_api_key="")
    with pytest.raises(LLMConfigError, match="OPENAI_API_KEY"):
        with patch("altamira_gen.llm.openai_provider.openai.OpenAI"):
            OpenAIProvider(cfg)


def test_constructor_never_logs_key(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger="altamira_gen"):
        with patch("altamira_gen.llm.openai_provider.openai.OpenAI"):
            OpenAIProvider(_settings())
    for record in caplog.records:
        assert "sk-test-key" not in record.message


# ---------------------------------------------------------------------------
# generate_json — éxito con output_parsed nativo
# ---------------------------------------------------------------------------


def test_generate_json_returns_parsed_model() -> None:
    provider, mock_client = _make_provider()
    expected = _SimpleModel(result="ok", score=1)
    mock_response = MagicMock()
    mock_response.output_parsed = expected
    mock_client.responses.parse.return_value = mock_response

    result = provider.generate_json(
        system_prompt="sys",
        user_prompt="usr",
        response_model=_SimpleModel,
    )
    assert result == expected


def test_generate_json_passes_correct_params() -> None:
    provider, mock_client = _make_provider()
    mock_response = MagicMock()
    mock_response.output_parsed = _SimpleModel(result="x")
    mock_client.responses.parse.return_value = mock_response

    provider.generate_json(
        system_prompt="mi sistema",
        user_prompt="mi usuario",
        response_model=_SimpleModel,
        temperature=0.1,
    )

    call_kwargs = mock_client.responses.parse.call_args.kwargs
    assert call_kwargs["instructions"] == "mi sistema"
    assert call_kwargs["input"] == "mi usuario"
    assert call_kwargs["text_format"] is _SimpleModel
    assert call_kwargs["temperature"] == pytest.approx(0.1)
    assert call_kwargs["model"] == "gpt-4o"


# ---------------------------------------------------------------------------
# generate_json — fallback a output_text + extracción JSON
# ---------------------------------------------------------------------------


def test_generate_json_falls_back_to_output_text() -> None:
    provider, mock_client = _make_provider()
    mock_response = MagicMock()
    mock_response.output_parsed = None
    mock_response.output_text = '{"result": "fallback", "score": 5}'
    mock_client.responses.parse.return_value = mock_response

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert isinstance(result, _SimpleModel)
    assert result.result == "fallback"
    assert result.score == 5


def test_generate_json_fallback_invalid_json_raises() -> None:
    from altamira_gen.llm.exceptions import LLMInvalidJSONError

    provider, mock_client = _make_provider()
    mock_response = MagicMock()
    mock_response.output_parsed = None
    mock_response.output_text = "not json at all"
    mock_client.responses.parse.return_value = mock_response

    with pytest.raises(LLMInvalidJSONError):
        provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SimpleModel
        )


def test_generate_json_fallback_schema_mismatch_raises() -> None:
    provider, mock_client = _make_provider()
    mock_response = MagicMock()
    mock_response.output_parsed = None
    mock_response.output_text = '{"unexpected_field": 99}'
    mock_client.responses.parse.return_value = mock_response

    # _SimpleModel.result es requerido — JSON sin "result" debe fallar validación
    with pytest.raises(LLMSchemaError):
        provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SimpleModel
        )


def test_generate_json_from_markdown_block() -> None:
    provider, mock_client = _make_provider()
    mock_response = MagicMock()
    mock_response.output_parsed = None
    mock_response.output_text = '```json\n{"result": "md", "score": 7}\n```'
    mock_client.responses.parse.return_value = mock_response

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result.result == "md"
    assert result.score == 7


# ---------------------------------------------------------------------------
# Errores mapeados a excepciones tipadas
# ---------------------------------------------------------------------------


def test_timeout_raises_llm_timeout_error() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.APITimeoutError(request=MagicMock())

    with pytest.raises(LLMTimeoutError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_connection_error_raises_llm_connection_error() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.APIConnectionError(request=MagicMock())

    with pytest.raises(LLMConnectionError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_auth_error_raises_llm_auth_error() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.AuthenticationError(
        message="Invalid API key",
        response=MagicMock(status_code=401, headers={}),
        body={},
    )

    with pytest.raises(LLMAuthError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_rate_limit_raises_llm_http_error_429() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.RateLimitError(
        message="rate limit",
        response=MagicMock(status_code=429, headers={}),
        body={},
    )

    with pytest.raises(LLMHTTPError) as exc_info:
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)
    assert exc_info.value.status_code == 429


def test_internal_server_error_raises_llm_http_error_500() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.InternalServerError(
        message="internal error",
        response=MagicMock(status_code=500, headers={}),
        body={},
    )

    with pytest.raises(LLMHTTPError) as exc_info:
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)
    assert exc_info.value.status_code == 500


def test_bad_request_raises_llm_http_error_400() -> None:
    provider, mock_client = _make_provider()
    mock_client.responses.parse.side_effect = openai.BadRequestError(
        message="bad request",
        response=MagicMock(status_code=400, headers={}),
        body={},
    )

    with pytest.raises(LLMHTTPError) as exc_info:
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)
    assert exc_info.value.status_code == 400


# ---------------------------------------------------------------------------
# Lógica de reintentos
# ---------------------------------------------------------------------------


def test_retries_on_timeout_then_succeeds() -> None:
    """Un timeout en el primer intento debe reintentarse."""
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    expected = _SimpleModel(result="retry_ok")
    ok_response = MagicMock()
    ok_response.output_parsed = expected

    mock_client.responses.parse.side_effect = [
        openai.APITimeoutError(request=MagicMock()),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result == expected
    assert mock_client.responses.parse.call_count == 2


def test_retries_on_http_429_then_succeeds() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    expected = _SimpleModel(result="retry_429")
    ok_response = MagicMock()
    ok_response.output_parsed = expected

    mock_client.responses.parse.side_effect = [
        openai.RateLimitError(
            message="limit", response=MagicMock(status_code=429, headers={}), body={}
        ),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result == expected
    assert mock_client.responses.parse.call_count == 2


def test_no_retry_on_auth_error() -> None:
    """HTTP 401 no debe reintentarse nunca."""
    cfg = _settings(llm_max_retries=3)
    provider, mock_client = _make_provider(cfg)

    mock_client.responses.parse.side_effect = openai.AuthenticationError(
        message="invalid key",
        response=MagicMock(status_code=401, headers={}),
        body={},
    )

    with pytest.raises(LLMAuthError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)

    assert mock_client.responses.parse.call_count == 1


def test_retries_on_http_500() -> None:
    """HTTP 500 debe reintentarse."""
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    expected = _SimpleModel(result="ok_after_500")
    ok_response = MagicMock()
    ok_response.output_parsed = expected

    mock_client.responses.parse.side_effect = [
        openai.InternalServerError(
            message="oops", response=MagicMock(status_code=500, headers={}), body={}
        ),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result == expected


def test_exhausted_retries_raises_last_error() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    mock_client.responses.parse.side_effect = openai.APITimeoutError(request=MagicMock())

    with pytest.raises(LLMTimeoutError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)

    assert mock_client.responses.parse.call_count == 3  # 1 + 2 reintentos


# ---------------------------------------------------------------------------
# Seguridad: las claves no deben aparecer en logs
# ---------------------------------------------------------------------------


def test_api_key_not_in_logs(caplog: pytest.LogCaptureFixture) -> None:
    cfg = _settings(openai_api_key="sk-SECRET-KEY-12345")
    provider, mock_client = _make_provider(cfg)
    ok_response = MagicMock()
    ok_response.output_parsed = _SimpleModel(result="x")
    mock_client.responses.parse.return_value = ok_response

    with caplog.at_level(logging.DEBUG, logger="altamira_gen"):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)

    for record in caplog.records:
        assert "sk-SECRET-KEY-12345" not in record.message


# ---------------------------------------------------------------------------
# repr
# ---------------------------------------------------------------------------


def test_repr() -> None:
    provider, _ = _make_provider()
    assert "OpenAIProvider" in repr(provider)
    assert "gpt-4o" in repr(provider)
