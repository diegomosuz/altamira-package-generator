"""Pruebas unitarias de SemanticModelBuilder."""

from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.generation.semantic_builder import SemanticModelBuilder
from altamira_gen.registry.artifact_registry import ArtifactRegistry

FIXTURE_BP = Path(__file__).parents[2] / "fixtures" / "blueprints" / "prestamos_baja.json"
FIXTURE_SEM = Path(__file__).parents[2] / "fixtures" / "semantic" / "prestamos_baja"


def _load_bp() -> PackageBlueprint:
    return PackageBlueprint.model_validate_json(FIXTURE_BP.read_text(encoding="utf-8"))


def _make_registry() -> ArtifactRegistry:
    return ArtifactRegistry(_load_bp())


# ---------------------------------------------------------------------------
# Modo fixture
# ---------------------------------------------------------------------------


def test_fixture_mode_loads_pgm001() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-001")
    assert model.program_id == "PGM-001"
    assert model.physical_name == "ARPPRE001"


def test_fixture_mode_loads_pgm002() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-002")
    assert model.physical_name == "ARPPRE002"


def test_fixture_mode_loads_pgm003() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-003")
    assert model.program_type == "SUBROUTINE"


def test_fixture_mode_pgm003_has_linkage_section() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-003")
    assert len(model.linkage_section) > 0


def test_fixture_mode_pgm001_has_paragraphs() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-001")
    assert len(model.paragraphs) > 0
    names = [p.name for p in model.paragraphs]
    assert "0000-INICIO" in names


def test_fixture_mode_pgm001_has_sql_statements() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-001")
    all_sql = [s for p in model.paragraphs for s in p.sql_statements]
    assert len(all_sql) > 0


def test_fixture_mode_missing_falls_back_to_deterministic(tmp_path: Path) -> None:
    """Fixture dir exists but has no file for this program → fallback."""
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=tmp_path)
    model = builder.build("PGM-001")
    assert model.program_id == "PGM-001"


def test_fixture_mode_pgm001_copybooks() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    model = builder.build("PGM-001")
    assert "ARCPRE001" in model.copybooks
    assert "ARCPRE002" in model.copybooks


# ---------------------------------------------------------------------------
# Modo determinístico (sin LLM)
# ---------------------------------------------------------------------------


def test_deterministic_mode_builds_program() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    assert model.program_id == "PGM-001"


def test_deterministic_batch_no_linkage_section() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    assert model.linkage_section == []


def test_deterministic_subroutine_has_linkage_section() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-003")
    assert len(model.linkage_section) > 0


def test_deterministic_has_standard_paragraphs() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    names = [p.name for p in model.paragraphs]
    assert "0000-INICIO" in names
    assert "9000-FIN" in names


def test_deterministic_preserves_target_loc() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    assert model.target_loc == 3500


def test_deterministic_preserves_target_cyclomatic() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    assert model.target_cyclomatic == 10


def test_deterministic_includes_external_calls() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    model = builder.build("PGM-001")
    assert "ALTAUDIT" in model.calls_external


# ---------------------------------------------------------------------------
# build_all
# ---------------------------------------------------------------------------


def test_build_all_returns_all_programs() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg, fixture_dir=FIXTURE_SEM)
    models = builder.build_all()
    assert len(models) == 3


def test_build_all_all_valid_types() -> None:
    reg = _make_registry()
    builder = SemanticModelBuilder(reg)
    models = builder.build_all()
    types = {m.program_type for m in models}
    assert "BATCH" in types
    assert "SUBROUTINE" in types
