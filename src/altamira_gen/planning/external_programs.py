"""Carga del catálogo de programas externos permitidos en CALL."""

from pathlib import Path

import yaml

from altamira_gen._paths import CONFIG_DIR

_DEFAULT_CONFIG_DIR = CONFIG_DIR


def load_external_program_names(config_dir: Path | None = None) -> set[str]:
    """Lee external_programs.yaml y retorna el conjunto de nombres válidos."""
    cfg = config_dir or _DEFAULT_CONFIG_DIR
    path = cfg / "external_programs.yaml"
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    programs = data.get("programs", [])
    return {p["name"] for p in programs if isinstance(p, dict) and "name" in p}
