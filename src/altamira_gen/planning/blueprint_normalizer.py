"""Normalización de la respuesta LLM hacia un PackageBlueprint completo."""

import hashlib
import uuid
from datetime import UTC, datetime

from altamira_gen.domain.blueprint import (
    BatchFlow,
    BmsDefinition,
    BusinessRule,
    ColumnDefinition,
    CopybookDefinition,
    ExternalDependency,
    JobDefinition,
    OnlineFlow,
    PackageBlueprint,
    ProcDefinition,
    ProgramBlueprint,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import (
    AllocatedNames,
    ComplexityLevel,
    MetricTargets,
    QuantityAllocation,
)
from altamira_gen.planning.llm_schemas import PlannerResponse
from altamira_gen.planning.logical_ids import LogicalIds


def _build_physical_map(logical_ids: LogicalIds, names: AllocatedNames) -> dict[str, str]:
    mapping: dict[str, str] = {}

    for i, sys_id in enumerate(logical_ids.system_ids):
        mapping[sys_id] = names.systems[i]

    for prog_id, prog_name in zip(logical_ids.all_program_ids, names.all_programs):
        mapping[prog_id] = prog_name

    for copy_id, copy_name in zip(logical_ids.all_copybook_ids, names.all_copybooks):
        mapping[copy_id] = copy_name

    for i, table_id in enumerate(logical_ids.table_ids):
        if i < len(names.tables):
            mapping[table_id] = names.tables[i]

    for i, job_id in enumerate(logical_ids.job_ids):
        if i < len(names.jobs):
            mapping[job_id] = names.jobs[i]

    for i, proc_id in enumerate(logical_ids.proc_ids):
        if i < len(names.procs):
            mapping[proc_id] = names.procs[i]

    for i, bms_id in enumerate(logical_ids.bms_ids):
        if i < len(names.bms_maps):
            mapping[bms_id] = names.bms_maps[i]

    return mapping


def _build_metric_map(
    logical_ids: LogicalIds, targets: MetricTargets
) -> dict[str, tuple[int, int, int]]:
    result: dict[str, tuple[int, int, int]] = {}
    for i, prog_id in enumerate(logical_ids.all_program_ids):
        if i < targets.total_programs:
            result[prog_id] = (
                targets.loc_by_program[i],
                targets.cyclomatic_by_program[i],
                targets.coupling_by_program[i],
            )
    return result


class BlueprintNormalizer:
    """Construye un PackageBlueprint completo a partir de la respuesta semántica del LLM."""

    def normalize(
        self,
        response: PlannerResponse,
        allocation: QuantityAllocation,
        logical_ids: LogicalIds,
        run_id: str,
        unit_name: str,
        module_code: str,
        complexity: ComplexityLevel,
        catalog_hashes: dict[str, str] | None = None,
    ) -> PackageBlueprint:
        phys = _build_physical_map(logical_ids, allocation.names)
        metrics = _build_metric_map(logical_ids, allocation.targets)

        prog_by_id = {p.id: p for p in response.programs}
        rule_by_id = {r.id: r for r in response.rules}
        table_by_id = {t.id: t for t in response.tables}

        # Determine which tables each system owns (first reference wins)
        table_system: dict[str, int] = {}
        for si, sys_prog_ids in enumerate(logical_ids.programs_by_system):
            for prog_id in sys_prog_ids:
                ps = prog_by_id.get(prog_id)
                if ps:
                    for tid in ps.table_ids:
                        if tid not in table_system:
                            table_system[tid] = si
        for tid in logical_ids.table_ids:
            if tid not in table_system:
                table_system[tid] = 0

        # Build TableDefinition objects indexed by system
        tables_by_system: dict[int, list[TableDefinition]] = {
            i: [] for i in range(len(logical_ids.system_ids))
        }
        for tid in logical_ids.table_ids:
            ts = table_by_id.get(tid)
            if not ts:
                continue
            si = table_system.get(tid, 0)
            tables_by_system[si].append(TableDefinition(
                id=tid,
                physical_name=phys.get(tid, tid[:8]),
                description=ts.description,
                columns=[
                    ColumnDefinition(
                        name=col.name,
                        db2_type=col.db2_type,
                        length=col.length,
                        scale=col.scale,
                        nullable=col.nullable,
                        primary_key=col.primary_key,
                        description=col.description,
                    )
                    for col in ts.columns
                ],
                primary_keys=ts.primary_keys,
            ))

        # Build systems
        systems: list[SystemBlueprint] = []
        sys_semantics_by_id = {s.id: s for s in response.systems}

        for si, sys_id in enumerate(logical_ids.system_ids):
            sys_prog_ids = logical_ids.programs_by_system[si]
            sys_copy_ids = (
                logical_ids.copybooks_by_system[si]
                if si < len(logical_ids.copybooks_by_system)
                else []
            )
            sys_sem = sys_semantics_by_id.get(sys_id)

            programs: list[ProgramBlueprint] = []
            for prog_id in sys_prog_ids:
                ps = prog_by_id.get(prog_id)
                if not ps:
                    continue
                loc, cyc, coup = metrics.get(prog_id, (500, 5, 5))
                programs.append(ProgramBlueprint(
                    id=prog_id,
                    physical_name=phys.get(prog_id, prog_id[:8]),
                    program_type=ps.program_type,
                    description=ps.purpose,
                    target_loc=loc,
                    target_cyclomatic=cyc,
                    target_coupling=coup,
                    copybook_ids=list(sys_copy_ids),
                    table_ids=ps.table_ids,
                    calls_internal=[],
                    calls_external=ps.calls_external,
                    rule_ids=ps.rule_ids,
                ))

            copybooks = [
                CopybookDefinition(
                    id=copy_id,
                    physical_name=phys.get(copy_id, copy_id[:8]),
                )
                for copy_id in sys_copy_ids
            ]

            systems.append(SystemBlueprint(
                id=sys_id,
                physical_name=phys.get(sys_id, sys_id[:8]),
                description=sys_sem.purpose if sys_sem else "",
                programs=programs,
                copybooks=copybooks,
                tables=tables_by_system.get(si, []),
            ))

        # Business rules (sorted by ID)
        rules: list[BusinessRule] = []
        for rule_id in sorted(logical_ids.rule_ids):
            rs = rule_by_id.get(rule_id)
            if not rs:
                continue
            xml_id = f"XML-{rule_id}" if rs.requires_xml_validation else None
            parm_id = f"PARM-{rule_id}" if rs.requires_table_parameter else None
            rules.append(BusinessRule(
                id=rule_id,
                name=rs.name,
                description=rs.description,
                condition=RuleCondition(
                    expression=rs.condition_expression,
                    input_fields=rs.condition_input_fields,
                ),
                action=RuleAction(
                    description=rs.action_description,
                    error_code=rs.action_error_code,
                    error_message=rs.action_error_message,
                ),
                priority=int(rule_id.split("-")[1]),
                regulation_id=rs.regulation_id,
                program_id=rs.program_id,
                paragraph=rs.paragraph,
                xml_validation_id=xml_id,
                table_parameter_id=parm_id,
                test_cases=[dict(tc) for tc in rs.test_cases],
            ))

        # Jobs
        jobs = [
            JobDefinition(
                id=job_id,
                physical_name=phys.get(job_id, job_id[:8]),
                description=f"Job {job_id}",
            )
            for job_id in logical_ids.job_ids
        ]

        # Procs
        procs = [
            ProcDefinition(
                id=proc_id,
                physical_name=phys.get(proc_id, proc_id[:8]),
                description=f"Proc {proc_id}",
            )
            for proc_id in logical_ids.proc_ids
        ]

        # BMS maps
        bms_maps: list[BmsDefinition] = []
        bms_tx_map: dict[str, str] = {}
        for i, bms_id in enumerate(logical_ids.bms_ids):
            phys_name = phys.get(bms_id, bms_id[:8])
            tx_id = f"{module_code[:2]}{i + 1:02d}"[:4]
            bms_tx_map[bms_id] = tx_id
            bms_maps.append(BmsDefinition(
                id=bms_id,
                physical_name=phys_name,
                map_name=phys_name[:7],
                description=f"Mapa BMS {bms_id}",
                transaction_id=tx_id,
            ))

        # Batch flows
        batch_flows = [
            BatchFlow(
                id=bfl.id,
                name=bfl.name,
                description=bfl.description,
                job_id=bfl.job_id,
                step_program_ids=bfl.step_program_ids,
                frequency=bfl.frequency,
            )
            for bfl in response.batch_flows
        ]

        # Online flows
        online_flows = [
            OnlineFlow(
                id=ofl.id,
                name=ofl.name,
                description=ofl.description,
                transaction_id=bms_tx_map.get(ofl.bms_map_id, f"{module_code[:2]}01")
                if ofl.bms_map_id
                else f"{module_code[:2]}01",
                bms_map_id=ofl.bms_map_id,
                dialog_program_id=ofl.dialog_program_id,
            )
            for ofl in response.online_flows
        ]

        # External dependencies (deduplicated)
        ext_names: set[str] = set()
        for prog in response.programs:
            ext_names.update(prog.calls_external)
        ext_deps = [ExternalDependency(name=n, dep_type="PROGRAM") for n in sorted(ext_names)]

        bp_hash = hashlib.sha256(
            f"{run_id}{unit_name}{module_code}{complexity}".encode()
        ).hexdigest()[:16]

        return PackageBlueprint(
            id=str(uuid.uuid4()),
            run_id=run_id,
            complexity=complexity,
            unit_name=unit_name,
            module_code=module_code,
            systems=systems,
            jobs=jobs,
            procs=procs,
            bms_maps=bms_maps,
            batch_flows=batch_flows,
            online_flows=online_flows,
            rules=rules,
            external_dependencies=ext_deps,
            counts=allocation.counts,
            metric_targets=allocation.targets,
            catalog_hashes=catalog_hashes or {},
            blueprint_hash=bp_hash,
            created_at=datetime.now(UTC),
        )
