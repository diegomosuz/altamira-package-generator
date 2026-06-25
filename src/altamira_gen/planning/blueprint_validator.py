"""Validación de la respuesta LLM contra los IDs preasignados y el catálogo."""

from altamira_gen.domain.models import IssueSeverity, ValidationIssue
from altamira_gen.planning.llm_schemas import PlannerResponse
from altamira_gen.planning.logical_ids import LogicalIds
from altamira_gen.planning.regulations import RegulatoryCatalog

_VAGUE_PATTERNS: frozenset[str] = frozenset([
    "validar al cliente",
    "procesar correctamente",
    "aplicar normativa",
    "realizar controles",
    "verificar datos",
    "procesar datos",
    "hacer control",
])

_MIN_DESC_WORDS = 4


def _err(code: str, msg: str, component: str | None = None) -> ValidationIssue:
    return ValidationIssue(
        code=code, severity=IssueSeverity.ERROR, message=msg, component=component
    )


def _warn(code: str, msg: str, component: str | None = None) -> ValidationIssue:
    return ValidationIssue(
        code=code, severity=IssueSeverity.WARNING, message=msg, component=component
    )


class BlueprintValidator:
    """Valida que la respuesta del LLM respete los IDs y el catálogo preasignado."""

    def validate(
        self,
        response: PlannerResponse,
        logical_ids: LogicalIds,
        regulations: RegulatoryCatalog,
        external_programs: set[str],
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        issues.extend(self._check_system_ids(response, logical_ids))
        issues.extend(self._check_program_ids(response, logical_ids))
        issues.extend(self._check_rule_ids(response, logical_ids))
        issues.extend(self._check_table_ids(response, logical_ids))
        issues.extend(self._check_flow_ids(response, logical_ids))
        issues.extend(self._check_quantities(response, logical_ids))
        issues.extend(self._check_regulations(response, regulations))
        issues.extend(self._check_cross_refs(response, logical_ids, external_programs))
        issues.extend(self._check_rule_quality(response))
        return issues

    # ------------------------------------------------------------------
    # ID checks
    # ------------------------------------------------------------------

    def _check_system_ids(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        return self._check_id_set(
            [s.id for s in response.systems],
            set(logical_ids.system_ids),
            "SYS",
            "sistema",
        )

    def _check_program_ids(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        return self._check_id_set(
            [p.id for p in response.programs],
            set(logical_ids.all_program_ids),
            "PGM",
            "programa",
        )

    def _check_rule_ids(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        return self._check_id_set(
            [r.id for r in response.rules],
            set(logical_ids.rule_ids),
            "RN",
            "regla",
        )

    def _check_table_ids(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        return self._check_id_set(
            [t.id for t in response.tables],
            set(logical_ids.table_ids),
            "TAB",
            "tabla",
        )

    def _check_flow_ids(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        issues = self._check_id_set(
            [f.id for f in response.batch_flows],
            set(logical_ids.batch_flow_ids),
            "BFL",
            "flujo batch",
        )
        issues.extend(self._check_id_set(
            [f.id for f in response.online_flows],
            set(logical_ids.online_flow_ids),
            "OFL",
            "flujo online",
        ))
        return issues

    @staticmethod
    def _check_id_set(
        actual: list[str],
        expected: set[str],
        prefix: str,
        label: str,
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        seen: set[str] = set()
        for id_val in actual:
            if id_val in seen:
                issues.append(_err(
                    f"DUP-{prefix}", f"{label.capitalize()} duplicado: {id_val!r}", id_val
                ))
            elif id_val not in expected:
                issues.append(_err(
                    f"INV-{prefix}", f"ID de {label} inventado: {id_val!r}", id_val
                ))
            seen.add(id_val)
        for missing in sorted(expected - seen):
            issues.append(_err(
                f"MIS-{prefix}", f"{label.capitalize()} faltante: {missing!r}", missing
            ))
        return issues

    # ------------------------------------------------------------------
    # Quantity check
    # ------------------------------------------------------------------

    def _check_quantities(
        self, response: PlannerResponse, logical_ids: LogicalIds
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        checks = [
            ("sistemas", len(logical_ids.system_ids), len(response.systems)),
            ("programas", len(logical_ids.all_program_ids), len(response.programs)),
            ("reglas", len(logical_ids.rule_ids), len(response.rules)),
            ("tablas", len(logical_ids.table_ids), len(response.tables)),
            ("flujos batch", len(logical_ids.batch_flow_ids), len(response.batch_flows)),
            ("flujos online", len(logical_ids.online_flow_ids), len(response.online_flows)),
        ]
        for resource, expected, actual in checks:
            if expected != actual:
                issues.append(_err(
                    "QTY-MISMATCH",
                    f"Cantidad de {resource}: esperado {expected}, recibido {actual}",
                ))
        return issues

    # ------------------------------------------------------------------
    # Regulation check
    # ------------------------------------------------------------------

    def _check_regulations(
        self, response: PlannerResponse, regulations: RegulatoryCatalog
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for rule in response.rules:
            if rule.regulation_id is not None and rule.regulation_id not in regulations:
                issues.append(_err(
                    "INV-REG",
                    f"Regulación no válida en regla {rule.id!r}: {rule.regulation_id!r}",
                    rule.id,
                ))
        return issues

    # ------------------------------------------------------------------
    # Cross-reference checks
    # ------------------------------------------------------------------

    def _check_cross_refs(
        self,
        response: PlannerResponse,
        logical_ids: LogicalIds,
        external_programs: set[str],
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        valid_prog = set(logical_ids.all_program_ids)
        valid_tab = set(logical_ids.table_ids)
        valid_job = set(logical_ids.job_ids)
        valid_bms = set(logical_ids.bms_ids)
        valid_rules = set(logical_ids.rule_ids)

        for prog in response.programs:
            for tid in prog.table_ids:
                if tid not in valid_tab:
                    issues.append(_err(
                        "XREF-TABLE",
                        f"Programa {prog.id!r} referencia tabla inválida: {tid!r}",
                        prog.id,
                    ))
            for ext in prog.calls_external:
                if ext not in external_programs:
                    issues.append(_warn(
                        "XREF-EXT",
                        f"Programa {prog.id!r} llama a programa externo no catalogado: {ext!r}",
                        prog.id,
                    ))
            for rid in prog.rule_ids:
                if rid not in valid_rules:
                    issues.append(_err(
                        "XREF-RULE",
                        f"Programa {prog.id!r} referencia regla inválida: {rid!r}",
                        prog.id,
                    ))

        for rule in response.rules:
            if rule.program_id not in valid_prog:
                issues.append(_err(
                    "XREF-PROG",
                    f"Regla {rule.id!r} asignada a programa inválido: {rule.program_id!r}",
                    rule.id,
                ))

        for batch_flow in response.batch_flows:
            if batch_flow.job_id not in valid_job:
                issues.append(_err(
                    "XREF-JOB",
                    f"Flujo batch {batch_flow.id!r} referencia job inválido: "
                    f"{batch_flow.job_id!r}",
                    batch_flow.id,
                ))
            for pid in batch_flow.step_program_ids:
                if pid not in valid_prog:
                    issues.append(_err(
                        "XREF-STEP",
                        f"Flujo batch {batch_flow.id!r} referencia programa de paso inválido: "
                        f"{pid!r}",
                        batch_flow.id,
                    ))

        for online_flow in response.online_flows:
            if online_flow.dialog_program_id not in valid_prog:
                issues.append(_err(
                    "XREF-DIALOG",
                    f"Flujo online {online_flow.id!r} referencia programa inválido: "
                    f"{online_flow.dialog_program_id!r}",
                    online_flow.id,
                ))
            if online_flow.bms_map_id is not None and online_flow.bms_map_id not in valid_bms:
                issues.append(_err(
                    "XREF-BMS",
                    f"Flujo online {online_flow.id!r} referencia BMS inválido: "
                    f"{online_flow.bms_map_id!r}",
                    online_flow.id,
                ))

        return issues

    # ------------------------------------------------------------------
    # Rule quality check
    # ------------------------------------------------------------------

    def _check_rule_quality(self, response: PlannerResponse) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        for rule in response.rules:
            desc_lower = rule.description.lower()
            for pattern in _VAGUE_PATTERNS:
                if pattern in desc_lower:
                    issues.append(_warn(
                        "VAGUE-RULE",
                        f"Regla {rule.id!r}: descripción contiene patrón vago ({pattern!r})",
                        rule.id,
                    ))
                    break
            if len(rule.description.split()) < _MIN_DESC_WORDS:
                issues.append(_warn(
                    "SHORT-DESC",
                    f"Regla {rule.id!r}: descripción demasiado breve",
                    rule.id,
                ))
        return issues
