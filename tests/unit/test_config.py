"""Pruebas unitarias de la configuración de Altamira Gen."""

import pytest

from altamira_gen.config import LLMProviderName, Settings, get_settings


def _clean_settings(**overrides: str | int) -> Settings:
    """Crea una instancia de Settings sin leer el archivo .env, solo env vars."""
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        **overrides,  # type: ignore[arg-type]
    )


# ---------------------------------------------------------------------------
# Valores por defecto
# ---------------------------------------------------------------------------


def test_default_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in [
        "LLM_PROVIDER",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "PWC_GENAI_API_KEY",
        "PWC_GENAI_BASE_URL",
        "PWC_GENAI_MODEL",
        "LLM_TIMEOUT_SECONDS",
        "LLM_MAX_RETRIES",
        "ALTAMIRA_GEN_OUTPUT_DIR",
        "ALTAMIRA_GEN_RUNS_DIR",
        "ALTAMIRA_GEN_CACHE_DIR",
    ]:
        monkeypatch.delenv(k, raising=False)

    settings = _clean_settings()
    assert settings.llm_provider == LLMProviderName.openai


def test_default_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    settings = _clean_settings()
    assert settings.llm_timeout_seconds == 120


def test_default_max_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_MAX_RETRIES", raising=False)
    settings = _clean_settings()
    assert settings.llm_max_retries == 3


def test_default_output_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALTAMIRA_GEN_OUTPUT_DIR", raising=False)
    settings = _clean_settings()
    assert settings.altamira_gen_output_dir == "./output"


def test_default_runs_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALTAMIRA_GEN_RUNS_DIR", raising=False)
    settings = _clean_settings()
    assert settings.altamira_gen_runs_dir == "./runs"


def test_default_cache_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALTAMIRA_GEN_CACHE_DIR", raising=False)
    settings = _clean_settings()
    assert settings.altamira_gen_cache_dir == "./.cache/llm"


def test_api_keys_empty_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ["OPENAI_API_KEY", "PWC_GENAI_API_KEY"]:
        monkeypatch.delenv(k, raising=False)
    settings = _clean_settings()
    assert settings.openai_api_key == ""
    assert settings.pwc_genai_api_key == ""


# ---------------------------------------------------------------------------
# Sobrescritura desde env vars
# ---------------------------------------------------------------------------


def test_provider_overridden_by_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "pwc_gateway")
    settings = _clean_settings()
    assert settings.llm_provider == LLMProviderName.pwc_gateway


def test_timeout_overridden_by_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "60")
    settings = _clean_settings()
    assert settings.llm_timeout_seconds == 60


def test_max_retries_overridden_by_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MAX_RETRIES", "5")
    settings = _clean_settings()
    assert settings.llm_max_retries == 5


def test_output_dir_overridden_by_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALTAMIRA_GEN_OUTPUT_DIR", "/tmp/altamira/output")
    settings = _clean_settings()
    assert settings.altamira_gen_output_dir == "/tmp/altamira/output"


def test_pwc_gateway_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PWC_GENAI_BASE_URL", "https://gateway.pwc.example.com")
    monkeypatch.setenv("PWC_GENAI_MODEL", "openai.gpt-4o-2024-11-20")
    monkeypatch.setenv("PWC_GENAI_API_KEY", "test-api-key-xyz")
    settings = _clean_settings()
    assert settings.pwc_genai_base_url == "https://gateway.pwc.example.com"
    assert settings.pwc_genai_model == "openai.gpt-4o-2024-11-20"
    assert settings.pwc_genai_api_key == "test-api-key-xyz"


def test_invalid_provider_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "proveedor_inexistente")
    with pytest.raises(Exception):
        _clean_settings()


# ---------------------------------------------------------------------------
# get_settings con caché
# ---------------------------------------------------------------------------


def test_get_settings_returns_settings_instance() -> None:
    get_settings.cache_clear()
    try:
        cfg = get_settings()
        assert isinstance(cfg, Settings)
    finally:
        get_settings.cache_clear()


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()
    try:
        cfg1 = get_settings()
        cfg2 = get_settings()
        assert cfg1 is cfg2
    finally:
        get_settings.cache_clear()
