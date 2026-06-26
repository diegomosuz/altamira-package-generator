"""SqlValidator y DdlSnapshotValidator."""

import re
from pathlib import Path

from altamira_gen.validation.models import (
    ValidationCategory,
    ValidationContext,
    ValidationIssue,
    ValidationSeverity,
)

_EXEC_SQL_START = re.compile(r"\bEXEC\s+SQL\b", re.IGNORECASE)
_END_EXEC = re.compile(r"\bEND-EXEC\b", re.IGNORECASE)

# FROM table, INTO table, UPDATE table, JOIN table
_SQL_TABLE_REF = re.compile(
    r"\b(?:FROM|INTO|UPDATE|JOIN)\s+([A-Z0-9#@$_.]{1,27})",
    re.IGNORECASE,
)

# Palabras reservadas SQL/COBOL que no son nombres de tabla
_SQL_RESERVED = frozenset(
    {
        "END",
        "EXEC",
        "SELECT",
        "WHERE",
        "AND",
        "OR",
        "NOT",
        "SET",
        "VALUES",
        "ORDER",
        "GROUP",
        "HAVING",
        "FETCH",
        "NEXT",
        "FIRST",
        "PRIOR",
        "LAST",
        "CURRENT",
        "OF",
        "CURSOR",
        "DECLARE",
        "OPEN",
        "CLOSE",
        "WITH",
        "AS",
        "UNION",
        "ALL",
        "DISTINCT",
        "ON",
        "BY",
        "NULL",
        "IS",
        "INCLUDE",
    }
)
_DDL_COLUMN = re.compile(r"^\s+([A-Z0-9_#@$]{1,30})\s+", re.IGNORECASE)
_CSV_HEADER_SEP = re.compile(r"[,;]")


def _err(
    code: str,
    msg: str,
    *,
    severity: ValidationSeverity = ValidationSeverity.ERROR,
    file: str | None = None,
    artifact_id: str | None = None,
    suggestion: str | None = None,
    category: ValidationCategory = ValidationCategory.SQL,
) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=severity,
        category=category,
        message=msg,
        file=file,
        artifact_id=artifact_id,
        suggestion=suggestion,
    )


def _extract_sql_blocks(lines: list[str]) -> list[str]:
    """Extrae el texto de los bloques EXEC SQL ... END-EXEC."""
    blocks: list[str] = []
    current: list[str] = []
    in_block = False
    for line in lines:
        if len(line) > 6 and line[6] in ("*", "/"):
            continue
        content = line[7:72] if len(line) > 7 else ""
        if _EXEC_SQL_START.search(content):
            in_block = True
            current = [content]
        elif in_block:
            current.append(content)
            if _END_EXEC.search(content):
                blocks.append(" ".join(current))
                current = []
                in_block = False
    return blocks


class SqlValidator:
    """Verifica que las sentencias EXEC SQL usen tablas registradas."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        table_names: set[str] = {
            t.physical_name.upper() for t in ctx.registry.all_tables()
        }
        # También acepta nombre cualificado SCHEMA.TABLA
        qualified: set[str] = {
            e.metadata.get("schema", "DBOALT").upper()
            + "."
            + e.physical_name.upper()
            for e in ctx.registry.all_tables()
        }
        all_known = table_names | qualified

        for entry in ctx.registry.all_programs():
            file_path = ws / entry.relative_path
            if not file_path.is_file():
                continue
            try:
                lines = file_path.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            blocks = _extract_sql_blocks(lines)
            for block in blocks:
                for m in _SQL_TABLE_REF.finditer(block):
                    ref = m.group(1).upper()
                    # Quitar esquema si está incluido
                    bare = ref.split(".")[-1]
                    # Ignorar palabras reservadas SQL/COBOL y variables host (:VAR)
                    if bare in _SQL_RESERVED or ref.startswith(":"):
                        continue
                    if bare not in table_names and ref not in all_known:
                        issues.append(
                            _err(
                                "SQL-001",
                                f"Tabla SQL {ref!r} en {entry.relative_path} "
                                "no está en el registro",
                                file=entry.relative_path,
                                artifact_id=entry.logical_id,
                                suggestion=(
                                    "Agregar la tabla al blueprint o "
                                    "corregir la referencia SQL"
                                ),
                            )
                        )

        return issues


def _parse_ddl_columns(ddl_text: str) -> list[str]:
    """Extrae nombres de columnas de un DDL CREATE TABLE simple."""
    columns: list[str] = []
    in_table = False
    for line in ddl_text.splitlines():
        upper = line.upper().strip()
        if "CREATE TABLE" in upper:
            in_table = True
            continue
        if in_table:
            if upper.startswith(")"):
                break
            # Columna: empieza con un nombre válido seguido de un tipo
            m = _DDL_COLUMN.match(line)
            if m:
                col = m.group(1).upper()
                # Ignorar palabras clave de DDL
                if col not in {
                    "PRIMARY",
                    "UNIQUE",
                    "INDEX",
                    "CONSTRAINT",
                    "FOREIGN",
                    "CHECK",
                }:
                    columns.append(col)
    return columns


class DdlSnapshotValidator:
    """Verifica que DDL, CSV snapshot y DCLGEN sean consistentes entre sí."""

    def validate(self, ctx: ValidationContext) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ws = ctx.workspace

        for sys_bp in ctx.blueprint.systems:
            for tbl in sys_bp.tables:
                ddl_path = ws / "02-parametria" / "ddl" / f"{tbl.physical_name}.sql"
                csv_path = (
                    ws
                    / "02-parametria"
                    / "snapshots"
                    / f"{tbl.physical_name}.csv"
                )
                dclgen_name = ("D" + tbl.physical_name)[:8]
                dclgen_path = ws / "01-codigo" / "dclgen" / f"{dclgen_name}.cpy"

                # DDL existe
                if not ddl_path.is_file():
                    issues.append(
                        _err(
                            "DDL-001",
                            f"DDL faltante para tabla {tbl.physical_name}: "
                            f"{ddl_path.relative_to(ws).as_posix()}",
                            category=ValidationCategory.DDL_SNAPSHOT,
                            file=ddl_path.relative_to(ws).as_posix(),
                            artifact_id=tbl.id,
                            suggestion="Ejecutar DDL renderer para esta tabla",
                        )
                    )
                    continue

                ddl_text = ddl_path.read_text(encoding="utf-8")
                ddl_cols = _parse_ddl_columns(ddl_text)
                blueprint_cols = {c.name.upper() for c in tbl.columns}

                # CSV snapshot — solo warning si falta (no es crítico)
                if csv_path.is_file():
                    issues.extend(
                        _check_csv(csv_path, ddl_cols, tbl.physical_name, ws)
                    )

                # DCLGEN — columnas deben coincidir con DDL
                if dclgen_path.is_file():
                    issues.extend(
                        _check_dclgen(dclgen_path, blueprint_cols, tbl.physical_name, ws)
                    )

        return issues


def _check_csv(
    csv_path: Path,
    ddl_cols: list[str],
    table_name: str,
    ws: Path,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    try:
        header = csv_path.read_text(encoding="utf-8").splitlines()[0]
    except (IndexError, OSError):
        return issues
    csv_cols = [c.strip().upper() for c in _CSV_HEADER_SEP.split(header)]
    ddl_set = {c.upper() for c in ddl_cols}
    for col in csv_cols:
        if col and col not in ddl_set:
            issues.append(
                ValidationIssue(
                    code="DDL-002",
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.DDL_SNAPSHOT,
                    message=(
                        f"Columna CSV {col!r} de snapshot {table_name} "
                        "no existe en DDL"
                    ),
                    file=csv_path.relative_to(ws).as_posix(),
                    suggestion="Regenerar el snapshot CSV desde el DDL",
                )
            )
    return issues


def _check_dclgen(
    dclgen_path: Path,
    blueprint_cols: set[str],
    table_name: str,
    ws: Path,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    try:
        text = dclgen_path.read_text(encoding="utf-8").upper()
    except OSError:
        return issues
    for col in blueprint_cols:
        if col not in text:
            issues.append(
                ValidationIssue(
                    code="DDL-003",
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.DDL_SNAPSHOT,
                    message=(
                        f"Columna {col!r} del blueprint para {table_name} "
                        "no aparece en DCLGEN"
                    ),
                    file=dclgen_path.relative_to(ws).as_posix(),
                    suggestion="Regenerar DCLGEN desde DDL",
                )
            )
    return issues
