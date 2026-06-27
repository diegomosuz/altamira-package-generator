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


def _ok_response(json_str: str) -> MagicMock:
    """Mock de ChatCompletion con content listo para parsear."""
    mock_response = MagicMock()
    mock_response.choices[0].message.content = json_str
    return mock_response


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
# generate_json — éxito
# ---------------------------------------------------------------------------


def test_generate_json_returns_parsed_model() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"result": "ok", "score": 1}'
    )

    result = provider.generate_json(
        system_prompt="sys",
        user_prompt="usr",
        response_model=_SimpleModel,
    )
    assert isinstance(result, _SimpleModel)
    assert result.result == "ok"
    assert result.score == 1


def test_generate_json_passes_correct_params() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"result": "x", "score": 0}'
    )

    provider.generate_json(
        system_prompt="mi sistema",
        user_prompt="mi usuario",
        response_model=_SimpleModel,
        temperature=0.1,
    )

    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "gpt-4o"
    assert call_kwargs["messages"][0] == {"role": "system", "content": "mi sistema"}
    assert call_kwargs["messages"][1] == {"role": "user", "content": "mi usuario"}
    assert call_kwargs["response_format"]["type"] == "json_schema"
    assert call_kwargs["response_format"]["json_schema"]["name"] == "_SimpleModel"
    assert call_kwargs["response_format"]["json_schema"]["strict"] is True
    assert "schema" in call_kwargs["response_format"]["json_schema"]
    assert call_kwargs["temperature"] == pytest.approx(0.1)


def test_generate_json_schema_has_additional_properties_false() -> None:
    """El schema enviado a OpenAI debe tener additionalProperties: false en la raíz."""
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"result": "ok", "score": 0}'
    )

    provider.generate_json(
        system_prompt="s",
        user_prompt="u",
        response_model=_SimpleModel,
    )

    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    sent_schema = call_kwargs["response_format"]["json_schema"]["schema"]
    assert sent_schema.get("additionalProperties") is False
    assert set(sent_schema.get("required", [])) == set(sent_schema.get("properties", {}).keys())


# ---------------------------------------------------------------------------
# generate_json — parseo de contenido JSON
# ---------------------------------------------------------------------------


def test_generate_json_parses_json_from_content() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"result": "parsed", "score": 5}'
    )

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert isinstance(result, _SimpleModel)
    assert result.result == "parsed"
    assert result.score == 5


def test_generate_json_invalid_json_raises() -> None:
    from altamira_gen.llm.exceptions import LLMInvalidJSONError

    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response("not json at all")

    with pytest.raises(LLMInvalidJSONError):
        provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SimpleModel
        )


def test_generate_json_schema_mismatch_raises() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"unexpected_field": 99}'
    )

    with pytest.raises(LLMSchemaError):
        provider.generate_json(
            system_prompt="s", user_prompt="u", response_model=_SimpleModel
        )


def test_generate_json_from_markdown_block() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.return_value = _ok_response(
        '```json\n{"result": "md", "score": 7}\n```'
    )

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
    mock_client.chat.completions.create.side_effect = openai.APITimeoutError(
        request=MagicMock()
    )

    with pytest.raises(LLMTimeoutError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_connection_error_raises_llm_connection_error() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.side_effect = openai.APIConnectionError(
        request=MagicMock()
    )

    with pytest.raises(LLMConnectionError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_auth_error_raises_llm_auth_error() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.side_effect = openai.AuthenticationError(
        message="Invalid API key",
        response=MagicMock(status_code=401, headers={}),
        body={},
    )

    with pytest.raises(LLMAuthError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)


def test_rate_limit_raises_llm_http_error_429() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.side_effect = openai.RateLimitError(
        message="rate limit",
        response=MagicMock(status_code=429, headers={}),
        body={},
    )

    with pytest.raises(LLMHTTPError) as exc_info:
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)
    assert exc_info.value.status_code == 429


def test_internal_server_error_raises_llm_http_error_500() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.side_effect = openai.InternalServerError(
        message="internal error",
        response=MagicMock(status_code=500, headers={}),
        body={},
    )

    with pytest.raises(LLMHTTPError) as exc_info:
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)
    assert exc_info.value.status_code == 500


def test_bad_request_raises_llm_http_error_400() -> None:
    provider, mock_client = _make_provider()
    mock_client.chat.completions.create.side_effect = openai.BadRequestError(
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

    ok_response = _ok_response('{"result": "retry_ok", "score": 0}')
    mock_client.chat.completions.create.side_effect = [
        openai.APITimeoutError(request=MagicMock()),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result.result == "retry_ok"
    assert mock_client.chat.completions.create.call_count == 2


def test_retries_on_http_429_then_succeeds() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    ok_response = _ok_response('{"result": "retry_429", "score": 0}')
    mock_client.chat.completions.create.side_effect = [
        openai.RateLimitError(
            message="limit", response=MagicMock(status_code=429, headers={}), body={}
        ),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result.result == "retry_429"
    assert mock_client.chat.completions.create.call_count == 2


def test_no_retry_on_auth_error() -> None:
    """HTTP 401 no debe reintentarse nunca."""
    cfg = _settings(llm_max_retries=3)
    provider, mock_client = _make_provider(cfg)

    mock_client.chat.completions.create.side_effect = openai.AuthenticationError(
        message="invalid key",
        response=MagicMock(status_code=401, headers={}),
        body={},
    )

    with pytest.raises(LLMAuthError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)

    assert mock_client.chat.completions.create.call_count == 1


def test_retries_on_http_500() -> None:
    """HTTP 500 debe reintentarse."""
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    ok_response = _ok_response('{"result": "ok_after_500", "score": 0}')
    mock_client.chat.completions.create.side_effect = [
        openai.InternalServerError(
            message="oops", response=MagicMock(status_code=500, headers={}), body={}
        ),
        ok_response,
    ]

    result = provider.generate_json(
        system_prompt="s", user_prompt="u", response_model=_SimpleModel
    )
    assert result.result == "ok_after_500"


def test_exhausted_retries_raises_last_error() -> None:
    cfg = _settings(llm_max_retries=2)
    provider, mock_client = _make_provider(cfg)

    mock_client.chat.completions.create.side_effect = openai.APITimeoutError(
        request=MagicMock()
    )

    with pytest.raises(LLMTimeoutError):
        provider.generate_json(system_prompt="s", user_prompt="u", response_model=_SimpleModel)

    assert mock_client.chat.completions.create.call_count == 3  # 1 + 2 reintentos


# ---------------------------------------------------------------------------
# Seguridad: las claves no deben aparecer en logs
# ---------------------------------------------------------------------------


def test_api_key_not_in_logs(caplog: pytest.LogCaptureFixture) -> None:
    cfg = _settings(openai_api_key="sk-SECRET-KEY-12345")
    provider, mock_client = _make_provider(cfg)
    mock_client.chat.completions.create.return_value = _ok_response(
        '{"result": "x", "score": 0}'
    )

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
