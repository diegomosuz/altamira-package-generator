"""Renderer DDL SQL y snapshot CSV."""

import random
from pathlib import Path

from altamira_gen.domain.blueprint import TableDefinition
from altamira_gen.renderers.base import DDL_ENV


def render_ddl(tbl: TableDefinition, output_path: Path) -> None:
    tmpl = DDL_ENV.get_template("table.sql.j2")
    content = tmpl.render(tbl=tbl)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")


def render_snapshot(tbl: TableDefinition, output_path: Path, seed: int = 0, rows: int = 5) -> None:
    """Genera un CSV de muestra con filas sintéticas."""
    tmpl = DDL_ENV.get_template("snapshot.csv.j2")
    rng = random.Random(seed)
    sample_rows = [_synthetic_row(tbl, rng) for _ in range(rows)]
    content = tmpl.render(tbl=tbl, rows=sample_rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")


def _synthetic_row(tbl: TableDefinition, rng: random.Random) -> list[str]:
    row = []
    for col in tbl.columns:
        dt = col.db2_type.upper()
        if dt in ("INTEGER", "INT", "SMALLINT", "BIGINT"):
            row.append(str(rng.randint(1, 9999)))
        elif dt in ("DECIMAL", "NUMERIC"):
            row.append(f"{rng.uniform(0, 9999):.2f}")
        elif dt == "DATE":
            row.append("2024-01-01")
        elif dt == "TIMESTAMP":
            row.append("2024-01-01-00.00.00.000000")
        else:
            length = col.length or 10
            row.append("X" * min(length, 10))
    return row
