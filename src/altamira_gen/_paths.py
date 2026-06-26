"""Resolución de rutas para config/, templates/ y prompts/.

Soporta tanto desarrollo local (instalación editable, src/ layout)
como Docker (instalación no-editable con WORKDIR /app).

Cadena de búsqueda:
1. Variable de entorno ALTAMIRA_GEN_DATA_DIR si está definida.
2. parents[3] del módulo actual (proyecto raíz en desarrollo).
3. Path.cwd() — WORKDIR /app en el contenedor Docker.
"""

from __future__ import annotations

import os
from pathlib import Path

_PKG_FILE = Path(__file__)


def _find_dir(name: str) -> Path:
    env = os.environ.get("ALTAMIRA_GEN_DATA_DIR")
    if env:
        return Path(env) / name

    candidate = _PKG_FILE.parents[2] / name
    if candidate.is_dir():
        return candidate

    return Path.cwd() / name


def find_fixtures_dir(override: Path | None = None) -> Path:
    """Localiza tests/fixtures/ en desarrollo o /app/fixtures en Docker."""
    if override is not None:
        return override

    env = os.environ.get("ALTAMIRA_GEN_FIXTURES_DIR")
    if env:
        return Path(env)

    # runner.py is one sub-package deeper: parents[3] = project root in dev
    # Re-compute from _PKG_FILE which is src/altamira_gen/_paths.py:
    #   parents[2] = project root in dev
    candidate = _PKG_FILE.parents[2] / "tests" / "fixtures"
    if candidate.is_dir():
        return candidate

    # Docker: volume mounted at /app/fixtures
    docker = Path("/app/fixtures")
    if docker.is_dir():
        return docker

    return Path.cwd() / "tests" / "fixtures"


CONFIG_DIR: Path = _find_dir("config")
TEMPLATES_DIR: Path = _find_dir("templates")
PROMPTS_DIR: Path = _find_dir("prompts")
