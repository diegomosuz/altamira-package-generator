"""CobolFormatValidator: formato fijo COBOL, col 7, divisiones, placeholders."""

import re
from pathlib import Path

from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

_VALID_COL7 = frozenset(" */-D&")
_PLACEHOLDER = re.compile(r"\{\{.*?\}\}")
_DIVISIONS = ("IDENTIFICATION DIVISION", "DATA DIVISION", "PROCEDURE DIVISION")


def _issue(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    file: str | None = None,
    suggestion: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=ValidationCategory.COBOL_FORMAT,
        message=msg,
        file=file,
        suggestion=suggestion,
    )


class CobolFormatValidator:
    """Verifica formato fijo COBOL para cada programa .cbl del workspace."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        for entry in ctx.registry.all_programs():
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue  # STRUCT-002 ya lo reporta StructureValidator
            rel = entry.relative_path
            issues.extend(_validate_cobol_file(file_path, rel))

        return issues


def _validate_cobol_file(path: Path, rel: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return [
            _issue(
                "COBOL-000",
                f"No se pudo leer el archivo: {rel}",
                file=rel,
            )
        ]

    has_tab = False
    line_too_long = False
    bad_col7 = False
    has_placeholder = False
    found_divisions: set[str] = set()

    for lineno, raw in enumerate(lines, start=1):
        # Tabs
        if "\t" in raw:
            if not has_tab:
                issues.append(
                    _issue(
                        "COBOL-003",
                        f"{rel} línea {lineno}: carácter TAB (usar espacios en COBOL fijo)",
                        severity=ValidationSeverity.WARNING,
                        file=rel,
                        suggestion="Reemplazar TABs con espacios",
                    )
                )
            has_tab = True

        # Longitud ≤ 72
        if len(raw) > 72:
            if not line_too_long:
                issues.append(
                    _issue(
                        "COBOL-001",
                        f"{rel} línea {lineno}: longitud {len(raw)} > 72 columnas",
                        file=rel,
                        suggestion="Truncar o dividir la línea en columna 72",
                    )
                )
            line_too_long = True

        # Columna 7 (índice 6)
        if len(raw) > 6:
            col7 = raw[6]
            if col7 not in _VALID_COL7:
                if not bad_col7:
                    issues.append(
                        _issue(
                            "COBOL-005",
                            f"{rel} línea {lineno}: columna 7 inválida {col7!r} "
                            "(esperado espacio, *, /, D, -, &)",
                            severity=ValidationSeverity.WARNING,
                            file=rel,
                        )
                    )
                bad_col7 = True

        # Placeholders sin renderizar
        content = raw[7:] if len(raw) > 7 else ""
        if _PLACEHOLDER.search(content):
            if not has_placeholder:
                issues.append(
                    _issue(
                        "COBOL-004",
                        f"{rel} línea {lineno}: token de plantilla sin renderizar",
                        file=rel,
                        suggestion="Verificar la plantilla Jinja2 del renderer",
                    )
                )
            has_placeholder = True

        # Divisiones
        upper = raw.upper()
        for div in _DIVISIONS:
            if div in upper:
                found_divisions.add(div)

    # Divisiones mínimas
    for div in _DIVISIONS:
        if div not in found_divisions:
            issues.append(
                _issue(
                    "COBOL-002",
                    f"{rel}: división COBOL ausente: {div}",
                    file=rel,
                    suggestion=f"El renderer debe incluir {div}",
                )
            )

    return issues
