"""Pruebas del QuantityAllocator — determinismo, rangos y todas las complejidades."""

import pytest

from altamira_gen.domain.models import ArtifactCounts, ComplexityLevel, MetricTargets
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.quantity_allocator import QuantityAllocator

_REPO = ComplexityProfileRepository()


def _allocate(level: ComplexityLevel, seed: int = 42) -> tuple[ArtifactCounts, MetricTargets]:
    profile = _REPO.get(level)
    allocator = QuantityAllocator(profile, seed)
    return allocator.allocate()


# ---------------------------------------------------------------------------
# Determinismo — mismo seed → mismo resultado
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_same_seed_same_result(level: ComplexityLevel) -> None:
    counts_a, targets_a = _allocate(level, seed=999)
    counts_b, targets_b = _allocate(level, seed=999)
    assert counts_a == counts_b
    assert targets_a == targets_b


# ---------------------------------------------------------------------------
# Semillas diferentes → resultados distintos (con alta probabilidad)
# ---------------------------------------------------------------------------


def test_different_seeds_give_different_results() -> None:
    profile = _REPO.get(ComplexityLevel.MEDIA)
    results = set()
    for seed in range(10):
        counts, _ = QuantityAllocator(profile, seed).allocate()
        results.add(counts.num_rules)
    # Con MEDIA (8 posibles valores entre 13-20) esperamos variación
    assert len(results) > 1, "Semillas distintas deberían producir valores distintos"


# ---------------------------------------------------------------------------
# Todas las complejidades — conteos dentro de rango
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_counts_within_profile_ranges(level: ComplexityLevel) -> None:
    profile = _REPO.get(level)
    counts, targets = _allocate(level, seed=42)

    assert profile.systems.contains(counts.num_systems), (
        f"{level}: num_systems={counts.num_systems} fuera de {profile.systems}"
    )
    for n in counts.programs_per_system:
        assert profile.programs_per_system.contains(n), (
            f"{level}: programs_per_system={n} fuera de {profile.programs_per_system}"
        )
    for n in counts.copybooks_per_system:
        assert profile.copybooks_per_system.contains(n), (
            f"{level}: copybooks_per_system={n} fuera de {profile.copybooks_per_system}"
        )
    assert profile.tables.contains(counts.num_tables)
    assert profile.jobs.contains(counts.num_jobs)
    assert profile.bms_maps.contains(counts.num_bms_maps)
    assert profile.online_flows.contains(counts.num_online_flows)
    assert profile.batch_flows.contains(counts.num_batch_flows)
    assert profile.rules.contains(counts.num_rules)


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_metric_targets_within_profile_ranges(level: ComplexityLevel) -> None:
    profile = _REPO.get(level)
    _, targets = _allocate(level, seed=7)

    for loc in targets.loc_by_program:
        assert profile.loc_per_program.contains(loc), (
            f"{level}: loc_per_program={loc} fuera de {profile.loc_per_program}"
        )
    for cyc in targets.cyclomatic_by_program:
        assert profile.cyclomatic_per_program.contains(cyc), (
            f"{level}: cyclomatic_per_program={cyc} fuera de {profile.cyclomatic_per_program}"
        )
    for coup in targets.coupling_by_program:
        assert profile.coupling_per_program.contains(coup), (
            f"{level}: coupling_per_program={coup} fuera de {profile.coupling_per_program}"
        )


# ---------------------------------------------------------------------------
# Coherencia entre counts y targets
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_metric_targets_length_matches_total_programs(level: ComplexityLevel) -> None:
    counts, targets = _allocate(level, seed=42)
    assert targets.total_programs == counts.total_programs, (
        f"{level}: targets.total_programs={targets.total_programs} "
        f"!= counts.total_programs={counts.total_programs}"
    )


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_system_list_lengths_match_num_systems(level: ComplexityLevel) -> None:
    counts, _ = _allocate(level, seed=42)
    assert len(counts.programs_per_system) == counts.num_systems
    assert len(counts.copybooks_per_system) == counts.num_systems


# ---------------------------------------------------------------------------
# Propiedades de ArtifactCounts
# ---------------------------------------------------------------------------


def test_total_programs_property() -> None:
    counts, _ = _allocate(ComplexityLevel.BAJA, seed=1)
    assert counts.total_programs == sum(counts.programs_per_system)


def test_total_copybooks_property() -> None:
    counts, _ = _allocate(ComplexityLevel.BAJA, seed=1)
    assert counts.total_copybooks == sum(counts.copybooks_per_system)


# ---------------------------------------------------------------------------
# Modelo ArtifactCounts — validación
# ---------------------------------------------------------------------------


def test_artifact_counts_rejects_mismatched_programs_list() -> None:
    with pytest.raises(Exception, match="debe tener"):
        ArtifactCounts(
            num_systems=2,
            programs_per_system=[3],  # debería tener 2 elementos
            copybooks_per_system=[2, 3],
            num_tables=5,
            num_jobs=1,
            num_procs=0,
            num_bms_maps=1,
            num_online_flows=1,
            num_batch_flows=1,
            num_rules=10,
        )


def test_artifact_counts_rejects_mismatched_copybooks_list() -> None:
    with pytest.raises(Exception, match="debe tener"):
        ArtifactCounts(
            num_systems=1,
            programs_per_system=[3],
            copybooks_per_system=[2, 3],  # debería tener 1 elemento
            num_tables=5,
            num_jobs=1,
            num_procs=0,
            num_bms_maps=1,
            num_online_flows=1,
            num_batch_flows=1,
            num_rules=10,
        )


# ---------------------------------------------------------------------------
# Modelo MetricTargets — validación
# ---------------------------------------------------------------------------


def test_metric_targets_rejects_mismatched_lengths() -> None:
    with pytest.raises(Exception, match="misma longitud"):
        MetricTargets(
            loc_by_program=[1000, 2000],
            cyclomatic_by_program=[5],  # longitud distinta
            coupling_by_program=[10, 20],
        )
