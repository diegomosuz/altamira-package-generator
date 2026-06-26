"""Renderer base con motor Jinja2 compartido."""

from pathlib import Path
from xml.etree import ElementTree as ET

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from altamira_gen._paths import TEMPLATES_DIR

_TEMPLATES_ROOT = TEMPLATES_DIR


def _make_env(subdir: str) -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_ROOT / subdir)),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )


def _enforce_72(text: str) -> str:
    """Recorta cada línea COBOL a 72 columnas (cols 1–72)."""
    lines = []
    for line in text.splitlines():
        if len(line) > 72:
            lines.append(line[:72])
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def render_xml_checked(content: str, path: Path) -> None:
    """Escribe contenido XML solo si está bien formado; lanza si no."""
    try:
        ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError(f"XML mal formado en {path}: {exc}") from exc
    path.write_text(content, encoding="utf-8")


COBOL_ENV = _make_env("cobol")
COPYBOOK_ENV = _make_env("copybooks")
DCLGEN_ENV = _make_env("dclgen")
DDL_ENV = _make_env("ddl")
JCL_ENV = _make_env("jcl")
PROC_ENV = _make_env("procs")
BMS_ENV = _make_env("bms")
XML_ENV = _make_env("xml")
CONTROLM_ENV = _make_env("controlm")
