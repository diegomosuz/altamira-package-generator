"""Generación determinística de identificadores lógicos para el planner."""

from pydantic import BaseModel

from altamira_gen.domain.models import ArtifactCounts


class LogicalIds(BaseModel):
    """Identificadores lógicos preasignados para una ejecución de generación."""

    system_ids: list[str]
    programs_by_system: list[list[str]]
    copybooks_by_system: list[list[str]]
    rule_ids: list[str]
    table_ids: list[str]
    job_ids: list[str]
    proc_ids: list[str]
    bms_ids: list[str]
    batch_flow_ids: list[str]
    online_flow_ids: list[str]

    @property
    def all_program_ids(self) -> list[str]:
        return [pid for sys_pids in self.programs_by_system for pid in sys_pids]

    @property
    def all_copybook_ids(self) -> list[str]:
        return [cid for sys_cids in self.copybooks_by_system for cid in sys_cids]


def generate_logical_ids(counts: ArtifactCounts) -> LogicalIds:
    """Genera IDs lógicos determinísticos a partir de los counts asignados."""
    system_ids = [f"SYS-{i:03d}" for i in range(1, counts.num_systems + 1)]

    programs_by_system: list[list[str]] = []
    prog_idx = 1
    for n in counts.programs_per_system:
        sys_prog_ids = [f"PGM-{i:03d}" for i in range(prog_idx, prog_idx + n)]
        programs_by_system.append(sys_prog_ids)
        prog_idx += n

    copybooks_by_system: list[list[str]] = []
    copy_idx = 1
    for n in counts.copybooks_per_system:
        sys_copy_ids = [f"CPB-{i:03d}" for i in range(copy_idx, copy_idx + n)]
        copybooks_by_system.append(sys_copy_ids)
        copy_idx += n

    return LogicalIds(
        system_ids=system_ids,
        programs_by_system=programs_by_system,
        copybooks_by_system=copybooks_by_system,
        rule_ids=[f"RN-{i:03d}" for i in range(1, counts.num_rules + 1)],
        table_ids=[f"TAB-{i:03d}" for i in range(1, counts.num_tables + 1)],
        job_ids=[f"JOB-{i:03d}" for i in range(1, counts.num_jobs + 1)],
        proc_ids=[f"PRC-{i:03d}" for i in range(1, counts.num_procs + 1)],
        bms_ids=[f"BMS-{i:03d}" for i in range(1, counts.num_bms_maps + 1)],
        batch_flow_ids=[f"BFL-{i:03d}" for i in range(1, counts.num_batch_flows + 1)],
        online_flow_ids=[f"OFL-{i:03d}" for i in range(1, counts.num_online_flows + 1)],
    )
