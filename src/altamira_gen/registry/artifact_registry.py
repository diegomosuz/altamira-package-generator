"""Registro central de artefactos: única fuente de verdad para nombres y rutas."""

from altamira_gen.domain.blueprint import PackageBlueprint, ProgramBlueprint
from altamira_gen.registry.artifact_entry import (
    ArtifactEntry,
    ArtifactType,
    path_for,
)


class RegistryError(Exception):
    """Error de integridad en el registro de artefactos."""


class ArtifactRegistry:
    """Construye y expone el grafo de artefactos derivado de un PackageBlueprint."""

    def __init__(self, blueprint: PackageBlueprint) -> None:
        self._blueprint = blueprint
        self._entries: dict[str, ArtifactEntry] = {}
        self._by_physical: dict[str, str] = {}
        self._by_path: dict[str, str] = {}
        self._rule_val_ids: dict[str, str] = {}  # rule_id → val logical_id
        self._build()

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------

    def _add(self, entry: ArtifactEntry) -> None:
        if entry.logical_id in self._entries:
            raise RegistryError(f"ID duplicado: {entry.logical_id!r}")
        if entry.physical_name in self._by_physical and not entry.is_external:
            raise RegistryError(f"Nombre físico duplicado: {entry.physical_name!r}")
        if entry.relative_path in self._by_path and not entry.is_external:
            raise RegistryError(f"Ruta duplicada: {entry.relative_path!r}")
        self._entries[entry.logical_id] = entry
        if not entry.is_external:
            self._by_physical[entry.physical_name] = entry.logical_id
            self._by_path[entry.relative_path] = entry.logical_id

    def _build(self) -> None:
        bp = self._blueprint
        mod = bp.module_code

        # Externos
        for ext in bp.external_dependencies:
            self._add(
                ArtifactEntry(
                    logical_id=f"EXT-{ext.name}",
                    artifact_type=ArtifactType.EXTERNAL,
                    physical_name=ext.name,
                    relative_path=path_for(ArtifactType.EXTERNAL, ext.name),
                    is_external=True,
                    metadata={"dep_type": ext.dep_type},
                )
            )

        # Sistemas, copybooks, tablas, programas
        global_tbl_idx = 0
        for sys in bp.systems:
            for cb in sys.copybooks:
                self._add(
                    ArtifactEntry(
                        logical_id=cb.id,
                        artifact_type=ArtifactType.COPYBOOK,
                        physical_name=cb.physical_name,
                        relative_path=path_for(ArtifactType.COPYBOOK, cb.physical_name),
                        system_id=sys.id,
                    )
                )
            for tbl in sys.tables:
                global_tbl_idx += 1
                self._add(
                    ArtifactEntry(
                        logical_id=tbl.id,
                        artifact_type=ArtifactType.TABLE,
                        physical_name=tbl.physical_name,
                        relative_path=path_for(ArtifactType.TABLE, tbl.physical_name),
                        system_id=sys.id,
                    )
                )
                # DCLGEN: ARD{MOD}{NNN} con extensión .dclgen (contador global)
                dname = f"ARD{mod}{global_tbl_idx:03d}"
                dclgen_id = f"DCL-{tbl.id}"
                self._add(
                    ArtifactEntry(
                        logical_id=dclgen_id,
                        artifact_type=ArtifactType.DCLGEN,
                        physical_name=dname,
                        relative_path=path_for(ArtifactType.DCLGEN, dname),
                        system_id=sys.id,
                        metadata={"table_id": tbl.id},
                    )
                )
            for pgm in sys.programs:
                self._add(
                    ArtifactEntry(
                        logical_id=pgm.id,
                        artifact_type=ArtifactType.PROGRAM,
                        physical_name=pgm.physical_name,
                        relative_path=path_for(ArtifactType.PROGRAM, pgm.physical_name),
                        system_id=sys.id,
                        outgoing=list(pgm.calls_internal) + list(pgm.calls_external),
                        rule_ids=list(pgm.rule_ids),
                    )
                )

        # Jobs
        for job in bp.jobs:
            self._add(
                ArtifactEntry(
                    logical_id=job.id,
                    artifact_type=ArtifactType.JOB,
                    physical_name=job.physical_name,
                    relative_path=path_for(ArtifactType.JOB, job.physical_name),
                    outgoing=list(job.step_program_ids),
                )
            )

        # Procs
        for proc in bp.procs:
            self._add(
                ArtifactEntry(
                    logical_id=proc.id,
                    artifact_type=ArtifactType.PROC,
                    physical_name=proc.physical_name,
                    relative_path=path_for(ArtifactType.PROC, proc.physical_name),
                )
            )

        # BMS
        for bms in bp.bms_maps:
            self._add(
                ArtifactEntry(
                    logical_id=bms.id,
                    artifact_type=ArtifactType.BMS,
                    physical_name=bms.physical_name,
                    relative_path=path_for(ArtifactType.BMS, bms.physical_name),
                    metadata={"transaction_id": bms.transaction_id},
                )
            )

        # Validaciones XML: una por regla, auto-generadas (VAL-AR-{MOD}-{NNN})
        for rule_idx, rule in enumerate(bp.rules, 1):
            val_phys = f"VAL-AR-{mod}-{rule_idx:03d}"
            val_logical_id = val_phys
            self._rule_val_ids[rule.id] = val_logical_id
            self._add(
                ArtifactEntry(
                    logical_id=val_logical_id,
                    artifact_type=ArtifactType.VALIDACION,
                    physical_name=val_phys,
                    relative_path=path_for(ArtifactType.VALIDACION, val_phys),
                    rule_ids=[rule.id],
                    metadata={"rule_id": rule.id},
                )
            )

        # Flujos online → operativa (OP-AR-{MOD}-{NNN}) + dialogo (DLG-AR-{MOD}-{NNN})
        for flow_idx, online_flow in enumerate(bp.online_flows, 1):
            op_phys = f"OP-AR-{mod}-{flow_idx:03d}"
            self._add(
                ArtifactEntry(
                    logical_id=f"OPE-{online_flow.id}",
                    artifact_type=ArtifactType.OPERATIVA,
                    physical_name=op_phys,
                    relative_path=path_for(ArtifactType.OPERATIVA, op_phys),
                    metadata={"flow_id": online_flow.id},
                )
            )
            dlg_phys = f"DLG-AR-{mod}-{flow_idx:03d}"
            self._add(
                ArtifactEntry(
                    logical_id=f"DLG-{online_flow.id}",
                    artifact_type=ArtifactType.DIALOGO,
                    physical_name=dlg_phys,
                    relative_path=path_for(ArtifactType.DIALOGO, dlg_phys),
                    metadata={"flow_id": online_flow.id},
                )
            )

        # Control-M: CMD_AR_{MOD}_{NNN} por batch flow
        for flow_idx, batch_flow in enumerate(bp.batch_flows, 1):
            ctm_phys = f"CMD_AR_{mod}_{flow_idx:03d}"
            self._add(
                ArtifactEntry(
                    logical_id=f"CTM-{batch_flow.id}",
                    artifact_type=ArtifactType.CONTROLM,
                    physical_name=ctm_phys,
                    relative_path=path_for(ArtifactType.CONTROLM, ctm_phys),
                    metadata={"flow_id": batch_flow.id, "frequency": batch_flow.frequency},
                )
            )

        self._build_incoming()

    def _build_incoming(self) -> None:
        for entry in self._entries.values():
            for dep_id in entry.outgoing:
                if dep_id in self._entries:
                    self._entries[dep_id].incoming.append(entry.logical_id)

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def get(self, logical_id: str) -> ArtifactEntry:
        try:
            return self._entries[logical_id]
        except KeyError:
            raise RegistryError(f"ID no encontrado en el registro: {logical_id!r}") from None

    def get_program(self, logical_id: str) -> ArtifactEntry:
        e = self.get(logical_id)
        if e.artifact_type not in (ArtifactType.PROGRAM, ArtifactType.EXTERNAL):
            raise RegistryError(f"{logical_id!r} no es un programa")
        return e

    def get_table(self, logical_id: str) -> ArtifactEntry:
        e = self.get(logical_id)
        if e.artifact_type != ArtifactType.TABLE:
            raise RegistryError(f"{logical_id!r} no es una tabla")
        return e

    def get_copybook(self, logical_id: str) -> ArtifactEntry:
        e = self.get(logical_id)
        if e.artifact_type != ArtifactType.COPYBOOK:
            raise RegistryError(f"{logical_id!r} no es un copybook")
        return e

    def get_by_physical(self, physical_name: str) -> ArtifactEntry:
        lid = self._by_physical.get(physical_name)
        if lid is None:
            raise RegistryError(f"Nombre físico no encontrado: {physical_name!r}")
        return self._entries[lid]

    def all_of_type(self, artifact_type: ArtifactType) -> list[ArtifactEntry]:
        return [e for e in self._entries.values() if e.artifact_type == artifact_type]

    def all_programs(self) -> list[ArtifactEntry]:
        return self.all_of_type(ArtifactType.PROGRAM)

    def all_tables(self) -> list[ArtifactEntry]:
        return self.all_of_type(ArtifactType.TABLE)

    def all_copybooks(self) -> list[ArtifactEntry]:
        return self.all_of_type(ArtifactType.COPYBOOK)

    def all_jobs(self) -> list[ArtifactEntry]:
        return self.all_of_type(ArtifactType.JOB)

    def dependencies_of(self, logical_id: str) -> list[ArtifactEntry]:
        """Retorna los artefactos referenciados por este artefacto (outgoing)."""
        entry = self.get(logical_id)
        result = []
        for dep_id in entry.outgoing:
            if dep_id in self._entries:
                result.append(self._entries[dep_id])
        return result

    def rules_for_program(self, program_logical_id: str) -> list[str]:
        entry = self.get(program_logical_id)
        return list(entry.rule_ids)

    def program_blueprint(self, logical_id: str) -> ProgramBlueprint:
        """Devuelve el ProgramBlueprint del blueprint original para un programa."""
        for sys in self._blueprint.systems:
            for pgm in sys.programs:
                if pgm.id == logical_id:
                    return pgm
        raise RegistryError(f"ProgramBlueprint no encontrado para {logical_id!r}")

    def dclgen_for_table(self, table_logical_id: str) -> ArtifactEntry:
        dclgen_id = f"DCL-{table_logical_id}"
        return self.get(dclgen_id)

    def val_id_for_rule(self, rule_id: str) -> str:
        """Retorna el logical_id de la validación XML auto-generada para una regla."""
        try:
            return self._rule_val_ids[rule_id]
        except KeyError:
            raise RegistryError(
                f"No se encontró validación XML para regla {rule_id!r}"
            ) from None

    @property
    def blueprint(self) -> PackageBlueprint:
        return self._blueprint

    def all_entries(self) -> list[ArtifactEntry]:
        return list(self._entries.values())

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, logical_id: object) -> bool:
        return logical_id in self._entries
