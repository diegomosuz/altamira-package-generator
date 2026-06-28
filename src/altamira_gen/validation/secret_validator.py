"""SecretAndSyntheticDataValidator: detecta secretos y datos personales reales.

Dado que los artefactos se generan asistidos por un LLM, existe el riesgo de que el LLM
incluya patrones reconocibles de API keys, tokens o datos PII reales tomados de su
entrenamiento o de los prompts. Este validador escanea el texto de cada artefacto antes
de empaquetar.

Se distinguen dos categorías:
- ``SECRET-001``: credenciales y tokens (API keys, Bearer tokens, GitHub tokens).
- ``SECRET-002``: datos personales identificables (DNI, SSN, emails con dominio real).

Los payloads de respuesta del LLM no se registran en logs por la misma razón: podrían
contener fragmentos de datos semánticos sensibles del contexto bancario.
"""

import re

from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

# Patrones de API keys / tokens comunes
_SECRET_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"), "OpenAI API key"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9+/=]{32,}\b"), "Bearer token"),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{35}\b"), "Google API key"),
    (
        re.compile(r'(?i)(?:password|passwd|pwd|secret|api_key|apikey)\s*[=:]\s*["\']?\S{8,}'),
        "credencial embebida",
    ),
    (re.compile(r"\bghp_[A-Za-z0-9]{36}\b"), "GitHub token"),
]

# Patrones de PII real (no sintética)
_PII_PATTERNS = [
    # DNI/NIF español: 8 dígitos + letra verificadora (excluye rango sintético 00000000-09999999)
    (
        re.compile(r"\b(?!0{7})[1-9]\d{7}[A-Z]\b"),
        "posible DNI/NIF real",
    ),
    # Número de seguridad social USA (SSN): NNN-NN-NNNN
    (
        re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"),
        "posible SSN (EE.UU.)",
    ),
    # Email con dominio real (no @example.com, @test.* o @altamira-*)
    (
        re.compile(
            r"\b[A-Za-z0-9._%+\-]+@(?!example\.com|test\.|altamira)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
        ),
        "posible email real",
    ),
]

_TEXT_EXTENSIONS = {".cbl", ".cpy", ".jcl", ".proc", ".sql", ".xml", ".json", ".bms"}


def _err(
    code: str,
    msg: str,
    *,
    file: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=ValidationSeverity.ERROR,
        category=ValidationCategory.SECURITY,
        message=msg,
        file=file,
        suggestion=suggestion,
    )


class SecretAndSyntheticDataValidator:
    """Escanea el workspace buscando secretos y datos personales reales."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        for file_path in sorted(ws.rglob("*")):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in _TEXT_EXTENSIONS:
                continue
            rel = file_path.relative_to(ws).as_posix()
            try:
                text = file_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            reported_secret = False
            for pattern, label in _SECRET_PATTERNS:
                if pattern.search(text) and not reported_secret:
                    issues.append(
                        _err(
                            "SECRET-001",
                            f"Posible {label} detectado en {rel}",
                            file=rel,
                            suggestion=(
                                "Eliminar el secreto del artefacto. "
                                "Los secretos deben gestionarse como variables de entorno."
                            ),
                        )
                    )
                    reported_secret = True

            reported_pii = False
            for pattern, label in _PII_PATTERNS:
                if pattern.search(text) and not reported_pii:
                    issues.append(
                        _err(
                            "SECRET-002",
                            f"Posible {label} detectado en {rel}",
                            file=rel,
                            suggestion=(
                                "Verificar que sea dato sintético. "
                                "Los datos reales de personas no deben "
                                "aparecer en artefactos generados."
                            ),
                        )
                    )
                    reported_pii = True

        return issues
