"""Pruebas del PhysicalNameAllocator — formato, unicidad y determinismo."""

import re

import pytest

from altamira_gen.domain.models import AllocatedNames, ArtifactCounts, ComplexityLevel
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.name_allocator import PhysicalNameAllocator
from altamira_gen.planning.quantity_allocator import QuantityAllocator

_REPO = ComplexityProfileRepository()
_VALID_SYSTEM_TABLE = re.compile(r"^[A-Z0-9]{1,8}$")
_VALID_AR_NAME = re.compile(r"^AR[PCRJM][A-Z0-9]{3}[0-9]{3}$")


def _counts_baja(seed: int = 42) -> ArtifactCounts:
    profile = _REPO.get(ComplexityLevel.BAJA)
    counts, _ = QuantityAllocator(profile, seed).allocate()
    return counts


def _names_baja(seed: int = 42) -> AllocatedNames:
    counts = _counts_baja(seed)
    return PhysicalNameAllocator("PRE").allocate(counts)


# ---------------------------------------------------------------------------
# Formato de nombres
# ---------------------------------------------------------------------------


def test_system_names_valid_format() -> None:
    names = _names_baja()
    for name in names.systems:
        assert _VALID_SYSTEM_TABLE.match(name), f"Sistema: nombre inválido {name!r}"
        assert len(name) <= 8


def test_program_names_valid_format() -> None:
    names = _names_baja()
    for prog in names.all_programs:
        assert _VALID_AR_NAME.match(prog), f"Programa: nombre inválido {prog!r}"


def test_copybook_names_valid_format() -> None:
    names = _names_baja()
    for cb in names.all_copybooks:
        assert _VALID_AR_NAME.match(cb), f"Copybook: nombre inválido {cb!r}"


def test_table_names_valid_format() -> None:
    names = _names_baja()
    for t in names.tables:
        assert _VALID_SYSTEM_TABLE.match(t), f"Tabla: nombre inválido {t!r}"


def test_job_names_valid_format() -> None:
    names = _names_baja()
    for j in names.jobs:
        assert _VALID_AR_NAME.match(j), f"Job: nombre inválido {j!r}"


def test_proc_names_valid_format() -> None:
    names = _names_baja()
    for r in names.procs:
        assert _VALID_AR_NAME.match(r), f"Proc: nombre inválido {r!r}"


def test_bms_map_names_valid_format() -> None:
    names = _names_baja()
    for m in names.bms_maps:
        assert _VALID_AR_NAME.match(m), f"BMS map: nombre inválido {m!r}"


# ---------------------------------------------------------------------------
# Prefijo del módulo
# ---------------------------------------------------------------------------


def test_all_names_contain_module_code() -> None:
    names = _names_baja()
    # Sistemas y tablas: PRE{S/T}{NNN} → empiezan con PRE
    for name in names.systems + names.tables:
        assert name.startswith("PRE"), f"Sistema/tabla {name!r} no empieza con 'PRE'"
    # Programas y copybooks: ARP/ARCPRE{NNN} → contienen PRE
    for name in names.all_programs + names.all_copybooks:
        assert "PRE" in name, f"Programa/copybook {name!r} no contiene 'PRE'"


def test_module_code_reflected_in_names() -> None:
    counts = _counts_baja()
    names = PhysicalNameAllocator("TAR").allocate(counts)
    assert all("TAR" in n for n in names.systems)
    assert all("TAR" in n for n in names.all_programs)


# ---------------------------------------------------------------------------
# Unicidad
# ---------------------------------------------------------------------------


def test_program_names_are_unique() -> None:
    names = _names_baja()
    progs = names.all_programs
    assert len(progs) == len(set(progs)), "Nombres de programas duplicados"


def test_copybook_names_are_unique() -> None:
    names = _names_baja()
    cbs = names.all_copybooks
    assert len(cbs) == len(set(cbs)), "Nombres de copybooks duplicados"


def test_table_names_are_unique() -> None:
    names = _names_baja()
    assert len(names.tables) == len(set(names.tables))


def test_job_names_are_unique() -> None:
    names = _names_baja()
    assert len(names.jobs) == len(set(names.jobs))


def test_no_cross_type_collisions_programs_vs_copybooks() -> None:
    names = _names_baja()
    progs = set(names.all_programs)
    cbs = set(names.all_copybooks)
    assert not progs.intersection(cbs), "Colisión entre nombres de programas y copybooks"


def test_no_cross_type_collisions_programs_vs_tables() -> None:
    names = _names_baja()
    progs = set(names.all_programs)
    tables = set(names.tables)
    assert not progs.intersection(tables)


# ---------------------------------------------------------------------------
# Determinismo
# ---------------------------------------------------------------------------


def test_same_inputs_give_same_names() -> None:
    counts = _counts_baja(seed=77)
    names_a = PhysicalNameAllocator("CUE").allocate(counts)
    names_b = PhysicalNameAllocator("CUE").allocate(counts)
    assert names_a == names_b


def test_different_module_codes_give_different_names() -> None:
    counts = _counts_baja()
    names_pre = PhysicalNameAllocator("PRE").allocate(counts)
    names_cue = PhysicalNameAllocator("CUE").allocate(counts)
    assert names_pre.all_programs != names_cue.all_programs


# ---------------------------------------------------------------------------
# Consistencia con counts
# ---------------------------------------------------------------------------


def test_system_count_matches() -> None:
    counts = _counts_baja()
    names = PhysicalNameAllocator("PRE").allocate(counts)
    assert len(names.systems) == counts.num_systems


def test_programs_by_system_count_matches() -> None:
    counts = _counts_baja()
    names = PhysicalNameAllocator("PRE").allocate(counts)
    for sys_idx, sys_progs in enumerate(names.programs_by_system):
        assert len(sys_progs) == counts.programs_per_system[sys_idx]


def test_total_programs_match() -> None:
    counts = _counts_baja()
    names = PhysicalNameAllocator("PRE").allocate(counts)
    assert len(names.all_programs) == counts.total_programs


def test_table_count_matches() -> None:
    counts = _counts_baja()
    names = PhysicalNameAllocator("PRE").allocate(counts)
    assert len(names.tables) == counts.num_tables


# ---------------------------------------------------------------------------
# Validación del modelo AllocatedNames
# ---------------------------------------------------------------------------


def test_allocated_names_rejects_mismatched_program_lists() -> None:
    with pytest.raises(Exception):
        AllocatedNames(
            systems=["PRES01", "PRES02"],
            programs_by_system=[["PREP001"]],  # 2 sistemas pero 1 sublista
            copybooks_by_system=[["PREC001"], ["PREC002"]],
            tables=[],
            jobs=[],
            procs=[],
            bms_maps=[],
        )


def test_all_programs_property() -> None:
    names = _names_baja()
    total = sum(len(p) for p in names.programs_by_system)
    assert len(names.all_programs) == total


def test_all_copybooks_property() -> None:
    names = _names_baja()
    total = sum(len(c) for c in names.copybooks_by_system)
    assert len(names.all_copybooks) == total


# ---------------------------------------------------------------------------
# Constructor — validaciones
# ---------------------------------------------------------------------------


def test_invalid_module_code_length_raises() -> None:
    with pytest.raises(ValueError, match="3 caracteres"):
        PhysicalNameAllocator("PR")


def test_invalid_module_code_lowercase_raises() -> None:
    with pytest.raises(ValueError, match="3 caracteres"):
        PhysicalNameAllocator("pre")


def test_valid_module_code_with_digits() -> None:
    allocator = PhysicalNameAllocator("P01")
    assert allocator is not None
