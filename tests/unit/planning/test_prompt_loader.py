"""Pruebas unitarias del PromptLoader."""

from pathlib import Path

import pytest

from altamira_gen.planning.errors import PromptLoadError
from altamira_gen.planning.prompt_loader import PromptLoader

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_prompt_dir(tmp_path: Path) -> Path:
    """Crea una estructura mínima de directorio de prompts para tests."""
    d = tmp_path / "prompts"
    (d / "planner").mkdir(parents=True)
    (d / "repair").mkdir(parents=True)
    (d / "planner" / "system_v1.txt").write_text("Sistema experto bancario.", encoding="utf-8")
    (d / "planner" / "user_v1.jinja2").write_text(
        "Unidad: {{ unit_name }}, Complejidad: {{ complexity }}", encoding="utf-8"
    )
    (d / "repair" / "planner_repair_v1.txt").write_text(
        "Reparar: {{ issues_json }}", encoding="utf-8"
    )
    return d


# ---------------------------------------------------------------------------
# load_system
# ---------------------------------------------------------------------------


def test_load_system_returns_content(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    content = loader.load_system("planner")
    assert "Sistema experto bancario." in content


def test_load_system_default_version(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    content = loader.load_system("planner", version="v1")
    assert len(content) > 0


def test_load_system_missing_raises_prompt_load_error(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError) as exc_info:
        loader.load_system("noexiste")
    assert "noexiste" in str(exc_info.value).lower() or "no encontrado" in str(exc_info.value)


def test_load_system_missing_version_raises(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError):
        loader.load_system("planner", version="v99")


# ---------------------------------------------------------------------------
# render_user
# ---------------------------------------------------------------------------


def test_render_user_substitutes_variables(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    result = loader.render_user("planner", {"unit_name": "Préstamos", "complexity": "MEDIA"})
    assert "Préstamos" in result
    assert "MEDIA" in result


def test_render_user_missing_template_raises(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError):
        loader.render_user("noexiste", {})


def test_render_user_missing_variable_raises(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError):
        loader.render_user("planner", {"unit_name": "X"})  # falta complexity


def test_render_user_with_full_context(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    result = loader.render_user("planner", {"unit_name": "Cuentas", "complexity": "ALTA"})
    assert "Cuentas" in result
    assert "ALTA" in result


# ---------------------------------------------------------------------------
# load_repair
# ---------------------------------------------------------------------------


def test_load_repair_returns_content(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    content = loader.load_repair("planner")
    assert "Reparar" in content


def test_load_repair_missing_raises(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError):
        loader.load_repair("noexiste")


def test_load_repair_version_v99_raises(tmp_path: Path) -> None:
    d = _make_prompt_dir(tmp_path)
    loader = PromptLoader(d)
    with pytest.raises(PromptLoadError):
        loader.load_repair("planner", version="v99")


# ---------------------------------------------------------------------------
# content_hash
# ---------------------------------------------------------------------------


def test_content_hash_length_16() -> None:
    h = PromptLoader.content_hash("hola mundo")
    assert len(h) == 16


def test_content_hash_deterministic() -> None:
    text = "contenido de prueba"
    assert PromptLoader.content_hash(text) == PromptLoader.content_hash(text)


def test_content_hash_different_for_different_content() -> None:
    assert PromptLoader.content_hash("a") != PromptLoader.content_hash("b")


def test_content_hash_empty_string() -> None:
    h = PromptLoader.content_hash("")
    assert len(h) == 16


# ---------------------------------------------------------------------------
# Default prompt dir (producción) — solo verifica que los archivos existen
# ---------------------------------------------------------------------------


def test_default_prompt_dir_system_exists() -> None:
    loader = PromptLoader()
    content = loader.load_system("planner")
    assert len(content) > 10


def test_default_prompt_dir_user_template_exists() -> None:
    loader = PromptLoader()
    # Solo verificar que el template se puede cargar; no rendrizamos sin contexto completo
    tmpl_path = loader._dir / "planner" / "user_v1.jinja2"
    assert tmpl_path.exists()


def test_default_prompt_dir_repair_exists() -> None:
    loader = PromptLoader()
    content = loader.load_repair("planner")
    assert len(content) > 10
