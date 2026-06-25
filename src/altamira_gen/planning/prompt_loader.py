"""Carga y renderizado de prompts versionados para el planner."""

import hashlib
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateNotFound

from altamira_gen.planning.errors import PromptLoadError

_DEFAULT_PROMPT_DIR = Path(__file__).parent.parent / "prompts"


class PromptLoader:
    """Carga prompts de texto y plantillas Jinja2 desde el directorio de prompts."""

    def __init__(self, prompt_dir: Path | None = None) -> None:
        self._dir = prompt_dir or _DEFAULT_PROMPT_DIR
        self._env = Environment(
            loader=FileSystemLoader(str(self._dir)),
            undefined=StrictUndefined,
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def load_system(self, name: str, version: str = "v1") -> str:
        """Carga el prompt de sistema para el nombre y versión dados."""
        path = self._dir / name / f"system_{version}.txt"
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise PromptLoadError(
                f"{name}/system_{version}.txt", "archivo no encontrado"
            )

    def render_user(self, name: str, context: dict, version: str = "v1") -> str:
        """Renderiza la plantilla Jinja2 de usuario con el contexto dado."""
        template_path = f"{name}/user_{version}.jinja2"
        try:
            tmpl = self._env.get_template(template_path)
            return tmpl.render(**context)
        except TemplateNotFound:
            raise PromptLoadError(template_path, "plantilla no encontrada")
        except Exception as exc:
            raise PromptLoadError(template_path, str(exc)) from exc

    def load_repair(self, name: str, version: str = "v1") -> str:
        """Carga el prompt de reparación semántica."""
        path = self._dir / "repair" / f"{name}_repair_{version}.txt"
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise PromptLoadError(
                f"repair/{name}_repair_{version}.txt", "archivo no encontrado"
            )

    @staticmethod
    def content_hash(content: str) -> str:
        """Retorna un hash SHA-256 de 16 chars del contenido."""
        return hashlib.sha256(content.encode()).hexdigest()[:16]
