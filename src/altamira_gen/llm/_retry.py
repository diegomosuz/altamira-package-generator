"""Lógica de reintento para errores transitorios de proveedores LLM."""

import logging
from collections.abc import Callable

from altamira_gen.llm.exceptions import LLMConnectionError, LLMError, LLMHTTPError, LLMTimeoutError

logger = logging.getLogger(__name__)

# Códigos HTTP que se consideran transitorios y por lo tanto reintentables.
_TRANSIENT_HTTP_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})


def is_transient(exc: LLMError) -> bool:
    """Retorna True si el error es transitorio y el reintento tiene sentido."""
    if isinstance(exc, (LLMTimeoutError, LLMConnectionError)):
        return True
    if isinstance(exc, LLMHTTPError) and exc.status_code in _TRANSIENT_HTTP_CODES:
        return True
    return False


def with_retry[T](fn: Callable[[], T], max_retries: int) -> T:
    """Ejecuta `fn()` reintentando hasta `max_retries` veces en errores transitorios.

    - Errores no transitorios (auth, configuración, JSON inválido, schema) se propagan de inmediato.
    - El último intento fallido siempre propaga la excepción sin suprimirla.
    """
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except LLMError as exc:
            if not is_transient(exc) or attempt == max_retries:
                raise
            logger.warning(
                "Error transitorio LLM (intento %d/%d): %s — reintentando.",
                attempt + 1,
                max_retries,
                type(exc).__name__,
            )
    # Rama inalcanzable: satisface al verificador de tipos.
    raise AssertionError("with_retry: bucle agotado sin retorno ni excepción")  # pragma: no cover
