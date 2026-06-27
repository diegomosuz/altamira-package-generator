"""Pruebas del ComplexityProfileRepository y del modelo ComplexityProfile."""

import pytest
import yaml

from altamira_gen.domain.models import ComplexityLevel, ComplexityProfile, IntRange
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository

# ---------------------------------------------------------------------------
# Carga básica
# ---------------------------------------------------------------------------


def test_repository_loads_all_four_levels() -> None:
    repo = ComplexityProfileRepository()
    for level in ComplexityLevel:
        profile = repo.get(level)
        assert profile.level == level


def test_repository_all_profiles_returns_four_entries() -> None:
    repo = ComplexityProfileRepository()
    profiles = repo.all_profiles()
    assert len(profiles) == 4
    assert set(profiles.keys()) == set(ComplexityLevel)


def test_repository_all_levels_returns_all() -> None:
    repo = ComplexityProfileRepository()
    assert set(repo.all_levels()) == set(ComplexityLevel)


# ---------------------------------------------------------------------------
# Campos obligatorios
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_profile_has_all_required_fields(level: ComplexityLevel) -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(level)
    required_fields = [
        "loc_system", "coupling_component", "package_score", "rules",
        "systems", "programs_per_system", "copybooks_per_system", "tables",
        "jobs", "procs", "bms_maps", "online_flows", "batch_flows",
        "loc_per_program", "cyclomatic_per_program", "coupling_per_program",
    ]
    for field in required_fields:
        assert hasattr(p, field), f"Falta campo {field!r} en perfil {level}"
        val = getattr(p, field)
        assert isinstance(val, IntRange), f"Campo {field!r} debe ser IntRange en perfil {level}"


# ---------------------------------------------------------------------------
# Rangos canónicos según SPEC_DECISIONS.md
# ---------------------------------------------------------------------------


def test_baja_loc_system_max_is_14000() -> None:
    repo = ComplexityProfileRepository()
    assert repo.get(ComplexityLevel.BAJA).loc_system.max == 14000


def test_media_loc_system_range() -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(ComplexityLevel.MEDIA)
    assert p.loc_system.min == 14046
    assert p.loc_system.max == 54847


def test_alta_loc_system_range() -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(ComplexityLevel.ALTA)
    assert p.loc_system.min == 54848
    assert p.loc_system.max == 248547


def test_muy_alta_loc_system_min_is_arithmetic_floor() -> None:
    # 20 programs/system × 4 systems × 8000 min LOC = 640000 (arithmetic floor for MUY_ALTA)
    repo = ComplexityProfileRepository()
    assert repo.get(ComplexityLevel.MUY_ALTA).loc_system.min == 640000


def test_baja_coupling_max_is_51() -> None:
    repo = ComplexityProfileRepository()
    assert repo.get(ComplexityLevel.BAJA).coupling_component.max == 51


def test_media_coupling_range() -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(ComplexityLevel.MEDIA)
    assert p.coupling_component.min == 52
    assert p.coupling_component.max == 277


def test_baja_rules_range_is_8_to_12() -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(ComplexityLevel.BAJA)
    assert p.rules.min == 8
    assert p.rules.max == 12


def test_muy_alta_rules_range_is_31_to_40() -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(ComplexityLevel.MUY_ALTA)
    assert p.rules.min == 31
    assert p.rules.max == 40


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_all_int_ranges_are_valid(level: ComplexityLevel) -> None:
    repo = ComplexityProfileRepository()
    p = repo.get(level)
    for field_name in ComplexityProfile.model_fields:
        val = getattr(p, field_name)
        if isinstance(val, IntRange):
            assert val.min <= val.max, (
                f"Perfil {level}: rango {field_name} tiene min > max"
            )
            assert val.min >= 0, (
                f"Perfil {level}: rango {field_name}.min debe ser >= 0"
            )


# ---------------------------------------------------------------------------
# Error — archivo no encontrado
# ---------------------------------------------------------------------------


def test_missing_file_raises_file_not_found(tmp_path: "pytest.TempPathFactory") -> None:
    with pytest.raises(FileNotFoundError, match="no encontrado"):
        ComplexityProfileRepository(config_dir=tmp_path)


def test_empty_profiles_raises_value_error(tmp_path: "pytest.TempPathFactory") -> None:
    bad_yaml = tmp_path / "complexity_profiles.yaml"
    bad_yaml.write_text("profiles: {}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        ComplexityProfileRepository(config_dir=tmp_path)


def test_partial_profiles_raises_missing_levels(tmp_path: "pytest.TempPathFactory") -> None:
    content = {"profiles": {"BAJA": {
        "level": "BAJA",
        "loc_system": {"min": 1, "max": 2},
        "coupling_component": {"min": 1, "max": 2},
        "package_score": {"min": 1, "max": 2},
        "rules": {"min": 1, "max": 2},
        "systems": {"min": 1, "max": 1},
        "programs_per_system": {"min": 1, "max": 2},
        "copybooks_per_system": {"min": 1, "max": 2},
        "tables": {"min": 1, "max": 2},
        "jobs": {"min": 1, "max": 2},
        "procs": {"min": 0, "max": 1},
        "bms_maps": {"min": 0, "max": 1},
        "online_flows": {"min": 0, "max": 1},
        "batch_flows": {"min": 1, "max": 2},
        "loc_per_program": {"min": 100, "max": 200},
        "cyclomatic_per_program": {"min": 1, "max": 5},
        "cyclomatic_system_max": 26,
        "coupling_per_program": {"min": 1, "max": 5},
        "programs_total": {"min": 1, "max": 2},
        "copybooks_total": {"min": 1, "max": 2},
    }}}
    (tmp_path / "complexity_profiles.yaml").write_text(yaml.dump(content), encoding="utf-8")
    with pytest.raises(ValueError, match="Faltan niveles"):
        ComplexityProfileRepository(config_dir=tmp_path)


def test_invalid_profile_data_raises_value_error(tmp_path: "pytest.TempPathFactory") -> None:
    content = {
        "profiles": {
            "BAJA": {"level": "BAJA", "loc_system": {"min": 100, "max": 50}},
        }
    }
    bad_yaml = tmp_path / "complexity_profiles.yaml"
    bad_yaml.write_text(yaml.dump(content), encoding="utf-8")
    with pytest.raises(ValueError):
        ComplexityProfileRepository(config_dir=tmp_path)


# ---------------------------------------------------------------------------
# Modelo IntRange
# ---------------------------------------------------------------------------


def test_int_range_contains() -> None:
    r = IntRange(min=5, max=10)
    assert r.contains(5)
    assert r.contains(7)
    assert r.contains(10)
    assert not r.contains(4)
    assert not r.contains(11)


def test_int_range_clamp() -> None:
    r = IntRange(min=5, max=10)
    assert r.clamp(3) == 5
    assert r.clamp(7) == 7
    assert r.clamp(15) == 10


def test_int_range_invalid_raises() -> None:
    with pytest.raises(Exception):
        IntRange(min=10, max=5)


# ---------------------------------------------------------------------------
# Modelo ComplexityProfile
# ---------------------------------------------------------------------------


def test_complexity_profile_model_validates_correctly() -> None:
    data = {
        "level": "BAJA",
        "loc_system": {"min": 2000, "max": 14045},
        "coupling_component": {"min": 5, "max": 51},
        "package_score": {"min": 1, "max": 20},
        "rules": {"min": 8, "max": 12},
        "systems": {"min": 1, "max": 1},
        "programs_per_system": {"min": 2, "max": 4},
        "copybooks_per_system": {"min": 2, "max": 5},
        "tables": {"min": 2, "max": 5},
        "jobs": {"min": 1, "max": 2},
        "procs": {"min": 0, "max": 1},
        "bms_maps": {"min": 0, "max": 2},
        "online_flows": {"min": 0, "max": 2},
        "batch_flows": {"min": 1, "max": 2},
        "loc_per_program": {"min": 500, "max": 4000},
        "cyclomatic_per_program": {"min": 2, "max": 15},
        "cyclomatic_system_max": 26,
        "coupling_per_program": {"min": 2, "max": 20},
        "programs_total": {"min": 2, "max": 4},
        "copybooks_total": {"min": 2, "max": 5},
    }
    profile = ComplexityProfile.model_validate(data)
    assert profile.level == ComplexityLevel.BAJA
    assert profile.loc_system.max == 14045
