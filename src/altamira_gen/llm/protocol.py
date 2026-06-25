"""Protocolo único de proveedor LLM."""

from typing import Protocol, runtime_checkable

from pydantic import BaseModel


@runtime_checkable
class LLMProvider(Protocol):
    """Interfaz que deben implementar todos los proveedores LLM."""

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float = 0.0,
    ) -> BaseModel:
        """Envía un prompt al LLM y retorna una instancia validada de `response_model`."""
        ...
