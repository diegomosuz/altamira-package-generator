"""Asignador determinístico de cantidades exactas de artefactos."""

import random

from altamira_gen.domain.models import ArtifactCounts, ComplexityProfile, IntRange, MetricTargets


def _pick(rng: random.Random, r: IntRange) -> int:
    """Elige un entero aleatorio dentro del rango inclusivo [r.min, r.max]."""
    return rng.randint(r.min, r.max)


class QuantityAllocator:
    """Asigna cantidades exactas de artefactos dentro de los rangos del perfil.

    Con el mismo perfil y seed produce siempre el mismo resultado (reproducible).
    """

    def __init__(self, profile: ComplexityProfile, seed: int) -> None:
        self._profile = profile
        self._seed = seed

    def allocate(self) -> tuple[ArtifactCounts, MetricTargets]:
        """Retorna (ArtifactCounts, MetricTargets) determinísticos para el seed dado."""
        rng = random.Random(self._seed)
        p = self._profile

        num_systems = _pick(rng, p.systems)
        programs_per_system = [_pick(rng, p.programs_per_system) for _ in range(num_systems)]
        copybooks_per_system = [_pick(rng, p.copybooks_per_system) for _ in range(num_systems)]
        num_tables = _pick(rng, p.tables)
        num_jobs = _pick(rng, p.jobs)
        num_procs = _pick(rng, p.procs)
        num_bms_maps = _pick(rng, p.bms_maps)
        num_online_flows = _pick(rng, p.online_flows)
        num_batch_flows = _pick(rng, p.batch_flows)
        num_rules = _pick(rng, p.rules)

        counts = ArtifactCounts(
            num_systems=num_systems,
            programs_per_system=programs_per_system,
            copybooks_per_system=copybooks_per_system,
            num_tables=num_tables,
            num_jobs=num_jobs,
            num_procs=num_procs,
            num_bms_maps=num_bms_maps,
            num_online_flows=num_online_flows,
            num_batch_flows=num_batch_flows,
            num_rules=num_rules,
        )

        total_programs = sum(programs_per_system)
        loc_by_program = [_pick(rng, p.loc_per_program) for _ in range(total_programs)]
        cyclomatic_by_program = [
            _pick(rng, p.cyclomatic_per_program) for _ in range(total_programs)
        ]
        coupling_by_program = [_pick(rng, p.coupling_per_program) for _ in range(total_programs)]

        targets = MetricTargets(
            loc_by_program=loc_by_program,
            cyclomatic_by_program=cyclomatic_by_program,
            coupling_by_program=coupling_by_program,
        )

        return counts, targets
