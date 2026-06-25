"""Asignador determinístico de nombres físicos de artefactos."""

import re

from altamira_gen.domain.models import AllocatedNames, ArtifactCounts

_MODULE_CODE_RE = re.compile(r"^[A-Z0-9]{3}$")


class PhysicalNameAllocator:
    """Genera nombres físicos de artefactos a partir del código de módulo y los conteos.

    Convenciones de nombres (máximo 8 caracteres, solo [A-Z0-9]):
      - Sistemas:   {MOD}S{NN}   e.g. PRES01
      - Programas:  {MOD}P{NNN}  e.g. PREP001  (numerados globalmente)
      - Copybooks:  {MOD}C{NNN}  e.g. PREC001  (numerados globalmente)
      - Tablas:     {MOD}T{NNN}  e.g. PRET001
      - Jobs:       {MOD}J{NNN}  e.g. PREJ001
      - Procs:      {MOD}R{NNN}  e.g. PRER001
      - BMS maps:   {MOD}M{NNN}  e.g. PREM001

    Los nombres son puramente determinísticos dado module_code y counts.
    El parámetro seed se acepta para uniformidad de API pero no se usa
    (la secuencia numérica ya es determinística).
    """

    def __init__(self, module_code: str, seed: int = 0) -> None:
        if not _MODULE_CODE_RE.match(module_code):
            raise ValueError(
                f"module_code debe ser exactamente 3 caracteres [A-Z0-9], "
                f"recibido: {module_code!r}"
            )
        self._mod = module_code
        # seed aceptado para uniformidad de interfaz; no afecta la salida
        _ = seed

    def allocate(self, counts: ArtifactCounts) -> AllocatedNames:
        """Retorna AllocatedNames con todos los nombres físicos preasignados."""
        mod = self._mod

        systems = [f"{mod}S{i:02d}" for i in range(1, counts.num_systems + 1)]

        programs_by_system: list[list[str]] = []
        prog_idx = 1
        for n in counts.programs_per_system:
            names = [f"{mod}P{i:03d}" for i in range(prog_idx, prog_idx + n)]
            programs_by_system.append(names)
            prog_idx += n

        copybooks_by_system: list[list[str]] = []
        copy_idx = 1
        for n in counts.copybooks_per_system:
            names = [f"{mod}C{i:03d}" for i in range(copy_idx, copy_idx + n)]
            copybooks_by_system.append(names)
            copy_idx += n

        tables = [f"{mod}T{i:03d}" for i in range(1, counts.num_tables + 1)]
        jobs = [f"{mod}J{i:03d}" for i in range(1, counts.num_jobs + 1)]
        procs = [f"{mod}R{i:03d}" for i in range(1, counts.num_procs + 1)]
        bms_maps = [f"{mod}M{i:03d}" for i in range(1, counts.num_bms_maps + 1)]

        return AllocatedNames(
            systems=systems,
            programs_by_system=programs_by_system,
            copybooks_by_system=copybooks_by_system,
            tables=tables,
            jobs=jobs,
            procs=procs,
            bms_maps=bms_maps,
        )
