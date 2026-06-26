"""Genera reporte consolidado de smoke tests en runs/smoke-tests/<timestamp>/report.json.

Reglas de overall_status:
  - PASS solo cuando todos los perfiles full-scale (reduced_scale=False) tienen status=PASS
    Y hay al menos un perfil full-scale ejecutado.
  - REDUCED_ONLY nunca incrementa profiles_passed.
  - Si todos son REDUCED_ONLY, overall_status=FAIL (no hay certificación real).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from altamira_gen.smoke.runner import (
    STATUS_ERROR,
    STATUS_FAIL,
    STATUS_PASS,
    STATUS_REDUCED_ONLY,
    SmokeTestResult,
)


def write_report(
    results: list[SmokeTestResult],
    report_dir: Path,
) -> Path:
    """Escribe report.json y retorna la ruta del archivo generado."""
    report_dir.mkdir(parents=True, exist_ok=True)

    full_scale = [r for r in results if not r.reduced_scale]
    reduced_scale = [r for r in results if r.reduced_scale]

    profiles_passed = sum(1 for r in full_scale if r.status == STATUS_PASS)
    profiles_failed = sum(1 for r in full_scale if r.status == STATUS_FAIL)
    profiles_error = sum(1 for r in results if r.status == STATUS_ERROR)
    profiles_reduced_only = sum(1 for r in reduced_scale if r.status == STATUS_REDUCED_ONLY)

    # overall_status=PASS solo si hay al menos un full-scale y todos son PASS
    overall_pass = (
        len(full_scale) > 0
        and profiles_passed == len(full_scale)
        and profiles_failed == 0
        and profiles_error == 0
    )
    overall_status = STATUS_PASS if overall_pass else STATUS_FAIL

    summary = {
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "overall_status": overall_status,
        "profiles_tested": len(results),
        "profiles_tested_full_scale": len(full_scale),
        "profiles_tested_reduced_scale": len(reduced_scale),
        "profiles_passed": profiles_passed,
        "profiles_failed": profiles_failed,
        "profiles_reduced_only": profiles_reduced_only,
        "profiles_error": profiles_error,
        "results": [r.as_dict() for r in results],
    }

    report_path = report_dir / "report.json"
    report_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return report_path
