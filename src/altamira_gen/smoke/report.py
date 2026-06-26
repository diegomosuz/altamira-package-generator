"""Genera reporte consolidado de smoke tests en runs/smoke-tests/<timestamp>/report.json."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from altamira_gen.smoke.runner import SmokeTestResult


def write_report(
    results: list[SmokeTestResult],
    report_dir: Path,
) -> Path:
    """Escribe report.json y retorna la ruta del archivo generado."""
    report_dir.mkdir(parents=True, exist_ok=True)

    all_pass = all(r.status == "PASS" for r in results)
    summary = {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "overall_status": "PASS" if all_pass else "FAIL",
        "profiles_tested": len(results),
        "profiles_passed": sum(1 for r in results if r.status == "PASS"),
        "profiles_failed": sum(1 for r in results if r.status != "PASS"),
        "results": [r.as_dict() for r in results],
    }

    report_path = report_dir / "report.json"
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return report_path
