"""Proveedor LLM falso para pruebas y desarrollo local sin consumo de APIs.

Se usa en lugar del proveedor real en tres contextos:
1. Suite estándar de pytest: garantiza tests determinísticos y sin costo por llamada.
2. Smoke-test CLI: valida los cuatro perfiles de complejidad contra la matriz oficial
   sin depender de disponibilidad o latencia del proveedor externo.
3. Generación con --blueprint-file + --semantic-fixtures: el LLM no se invoca porque
   toda la semántica viene de los fixtures del disco.

El uso de FakeLLMProvider en smoke-test no certifica la calidad semántica de una
respuesta LLM real; solo certifica la pipeline determinística (dimensionamiento, render,
métricas, validación, empaquetado).
"""

import logging

from pydantic import BaseModel

from altamira_gen.llm.exceptions import LLMError, LLMSchemaError

logger = logging.getLogger(__name__)


class FakeLLMProvider:
    """Proveedor que no realiza llamadas reales. Útil en tests y CI.

    Comportamiento:
    - Si se configura `fixed_response`, lo devuelve siempre (debe ser instancia de BaseModel).
    - Si se configura `raise_error`, lo lanza siempre.
    - Si ninguno está configurado, intenta construir una instancia vacía del `response_model`.
    """

    def __init__(
        self,
        fixed_response: BaseModel | None = None,
        raise_error: LLMError | None = None,
    ) -> None:
        if fixed_response is not None and raise_error is not None:
            raise ValueError("No se puede configurar fixed_response y raise_error simultáneamente.")
        self._fixed_response = fixed_response
        self._raise_error = raise_error

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[BaseModel],
        temperature: float = 0.0,
    ) -> BaseModel:
        logger.debug(
            "FakeLLMProvider.generate_json — schema=%s (sin llamada real)",
            response_model.__name__,
        )

        if self._raise_error is not None:
            raise self._raise_error

        if self._fixed_response is not None:
            if not isinstance(self._fixed_response, response_model):
                configured = type(self._fixed_response).__name__
                raise LLMSchemaError(
                    f"FakeLLMProvider: la respuesta configurada es {configured}, "
                    f"se esperaba {response_model.__name__}."
                )
            return self._fixed_response

        raise LLMSchemaError(
            f"FakeLLMProvider: no se configuró respuesta para {response_model.__name__}. "
            "Usar FakeLLMProvider(fixed_response=...) en el test."
        )

    def __repr__(self) -> str:
        if self._raise_error is not None:
            return f"FakeLLMProvider(raise_error={type(self._raise_error).__name__})"
        if self._fixed_response is not None:
            return f"FakeLLMProvider(fixed_response={type(self._fixed_response).__name__})"
        return "FakeLLMProvider(unconfigured)"
