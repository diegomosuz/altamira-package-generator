"""Configuración de la aplicación cargada desde variables de entorno.

Usa ``pydantic-settings`` para leer el archivo ``.env`` (si existe) y las variables de
entorno del sistema. El orden de precedencia es: variable de entorno > ``.env`` > default.

``get_settings()`` está cacheada con ``lru_cache`` para que la configuración se cargue
una sola vez por proceso. En tests, llamar a ``get_settings.cache_clear()`` antes de
modificar variables de entorno para evitar efectos de caché entre tests.
"""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMProviderName(StrEnum):
    openai = "openai"
    pwc_gateway = "pwc_gateway"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Proveedor activo
    llm_provider: LLMProviderName = LLMProviderName.openai

    # OpenAI
    openai_api_key: str = Field(default="")
    openai_model: str = Field(default="gpt-4o")

    # PwC GenAI Gateway
    pwc_genai_api_key: str = Field(default="")
    pwc_genai_base_url: str = Field(default="")
    pwc_genai_model: str = Field(default="openai.gpt-4o-2024-11-20")

    # Comportamiento del cliente LLM
    llm_timeout_seconds: int = Field(default=120, ge=1)
    llm_max_retries: int = Field(default=3, ge=0)

    # Directorios de trabajo
    altamira_gen_output_dir: str = Field(default="./output")
    altamira_gen_runs_dir: str = Field(default="./runs")
    altamira_gen_cache_dir: str = Field(default="./.cache/llm")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna la configuración global (cacheada). Usar get_settings.cache_clear() en tests."""
    return Settings()
