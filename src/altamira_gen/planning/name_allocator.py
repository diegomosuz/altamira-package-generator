"""Asignador determinístico de nombres físicos de artefactos."""

import re

from altamira_gen.domain.models import AllocatedNames, ArtifactCounts

_MODULE_CODE_RE = re.compile(r"^[A-Z0-9]{3}$")


class PhysicalNameAllocator:
    """Genera nombres físicos de artefactos a partir del código de módulo y los conteos.

    Convenciones de nombres Altamira (AR{TIPO}{MOD}{NNN}):
      - Sistemas:   {MOD}S{NN}      e.g. PRES01     (identificador lógico, no COBOL)
      - Programas:  ARP{MOD}{NNN}   e.g. ARPPRE001
      - Copybooks:  ARC{MOD}{NNN}   e.g. ARCPRE001
      - Tablas:     {MOD}T{NNN}     e.g. PRET001    (nombre DB2, sin prefijo AR)
      - Jobs:       ARJ{MOD}{NNN}   e.g. ARJPRE001
      - Procs:      ARR{MOD}{NNN}   e.g. ARRPRE001
      - BMS maps:   ARM{MOD}{NNN}   e.g. ARMPRE001

    Los DCLGEN (ARD{MOD}{NNN}) son asignados por el ArtifactRegistry
    en función del índice de tabla, no aquí.

    Los nombres son puramente determinísticos dado module_code y counts.
    El parámetro seed se acepta para uniformidad de API pero no se usa.
    """

    def __init__(self, module_code: str, seed: int = 0) -> None:
        if not _MODULE_CODE_RE.match(module_code):
            raise ValueError(
                f"module_code debe ser exactamente 3 caracteres [A-Z0-9], "
                f"recibido: {module_code!r}"
            )
        self._mod = module_code
        _ = seed

    def allocate(self, counts: ArtifactCounts) -> AllocatedNames:
        """Retorna AllocatedNames con todos los nombres físicos preasignados."""
        mod = self._mod

        systems = [f"{mod}S{i:02d}" for i in range(1, counts.num_systems + 1)]

        programs_by_system: list[list[str]] = []
        prog_idx = 1
        for n in counts.programs_per_system:
            names = [f"ARP{mod}{i:03d}" for i in range(prog_idx, prog_idx + n)]
            programs_by_system.append(names)
            prog_idx += n

        copybooks_by_system: list[list[str]] = []
        copy_idx = 1
        for n in counts.copybooks_per_system:
            names = [f"ARC{mod}{i:03d}" for i in range(copy_idx, copy_idx + n)]
            copybooks_by_system.append(names)
            copy_idx += n

        tables = [f"{mod}T{i:03d}" for i in range(1, counts.num_tables + 1)]
        jobs = [f"ARJ{mod}{i:03d}" for i in range(1, counts.num_jobs + 1)]
        procs = [f"ARR{mod}{i:03d}" for i in range(1, counts.num_procs + 1)]
        bms_maps = [f"ARM{mod}{i:03d}" for i in range(1, counts.num_bms_maps + 1)]

        return AllocatedNames(
            systems=systems,
            programs_by_system=programs_by_system,
            copybooks_by_system=copybooks_by_system,
            tables=tables,
            jobs=jobs,
            procs=procs,
            bms_maps=bms_maps,
        )
