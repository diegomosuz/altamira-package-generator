"""Pruebas del FakeLLMProvider."""

import pytest
from pydantic import BaseModel

from altamira_gen.llm.exceptions import LLMSchemaError, LLMTimeoutError
from altamira_gen.llm.fake_provider import FakeLLMProvider
from altamira_gen.llm.protocol import LLMProvider


class _SampleModel(BaseModel):
    value: str


class _OtherModel(BaseModel):
    number: int


# ---------------------------------------------------------------------------
# Implementa el protocolo
# ---------------------------------------------------------------------------


def test_fake_implements_protocol() -> None:
    provider = FakeLLMProvider(fixed_response=_SampleModel(value="x"))
    assert isinstance(provider, LLMProvider)


# ---------------------------------------------------------------------------
# fixed_response
# ---------------------------------------------------------------------------


def test_fixed_response_returned() -> None:
    expected = _SampleModel(value="hello")
    provider = FakeLLMProvider(fixed_response=expected)
    result = provider.generate_json(
        system_prompt="sys",
        user_prompt="usr",
        response_model=_SampleModel,
    )
    assert result is expected


def test_fixed_response_wrong_model_raises() -> None:
    provider = FakeLLMProvider(fixed_response=_OtherModel(number=42))
    with pytest.raises(LLMSchemaError, match="OtherModel|SampleModel"):
        provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            response_model=_SampleModel,
        )


# ---------------------------------------------------------------------------
# raise_error
# ---------------------------------------------------------------------------


def test_raise_error_is_propagated() -> None:
    provider = FakeLLMProvider(raise_error=LLMTimeoutError("timeout simulado"))
    with pytest.raises(LLMTimeoutError, match="timeout simulado"):
        provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            response_model=_SampleModel,
        )


# ---------------------------------------------------------------------------
# Sin configurar
# ---------------------------------------------------------------------------


def test_unconfigured_raises_schema_error() -> None:
    provider = FakeLLMProvider()
    with pytest.raises(LLMSchemaError, match="no se configuró"):
        provider.generate_json(
            system_prompt="sys",
            user_prompt="usr",
            response_model=_SampleModel,
        )


# ---------------------------------------------------------------------------
# Configuración inválida en constructor
# ---------------------------------------------------------------------------


def test_both_fixed_and_error_raises_value_error() -> None:
    with pytest.raises(ValueError):
        FakeLLMProvider(
            fixed_response=_SampleModel(value="x"),
            raise_error=LLMTimeoutError("t"),
        )


# ---------------------------------------------------------------------------
# repr
# ---------------------------------------------------------------------------


def test_repr_fixed_response() -> None:
    provider = FakeLLMProvider(fixed_response=_SampleModel(value="x"))
    assert "_SampleModel" in repr(provider) or "SampleModel" in repr(provider)


def test_repr_raise_error() -> None:
    provider = FakeLLMProvider(raise_error=LLMTimeoutError("t"))
    assert "LLMTimeoutError" in repr(provider)


def test_repr_unconfigured() -> None:
    provider = FakeLLMProvider()
    assert "unconfigured" in repr(provider)
