"""Pruebas de serialización/deserialización JSON de los modelos de dominio."""

import json

import pytest

from altamira_gen.domain.blueprint import (
    BusinessRule,
    ColumnDefinition,
    PackageBlueprint,
    ProgramBlueprint,
    ProgramType,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import (
    AllocatedNames,
    ArtifactCounts,
    ComplexityLevel,
    MetricTargets,
)
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.name_allocator import PhysicalNameAllocator
from altamira_gen.planning.quantity_allocator import QuantityAllocator

_REPO = ComplexityProfileRepository()


# ---------------------------------------------------------------------------
# ArtifactCounts
# ---------------------------------------------------------------------------


def test_artifact_counts_round_trip() -> None:
    counts = ArtifactCounts(
        num_systems=1,
        programs_per_system=[3],
        copybooks_per_system=[2],
        num_tables=4,
        num_jobs=1,
        num_procs=0,
        num_bms_maps=1,
        num_online_flows=1,
        num_batch_flows=1,
        num_rules=8,
    )
    json_str = counts.model_dump_json()
    restored = ArtifactCounts.model_validate_json(json_str)
    assert restored == counts


# ---------------------------------------------------------------------------
# MetricTargets
# ---------------------------------------------------------------------------


def test_metric_targets_round_trip() -> None:
    targets = MetricTargets(
        loc_by_program=[1000, 2000, 1500],
        cyclomatic_by_program=[5, 8, 6],
        coupling_by_program=[10, 15, 12],
    )
    json_str = targets.model_dump_json()
    restored = MetricTargets.model_validate_json(json_str)
    assert restored == targets


# ---------------------------------------------------------------------------
# AllocatedNames
# ---------------------------------------------------------------------------


def test_allocated_names_round_trip() -> None:
    names = AllocatedNames(
        systems=["PRES01"],
        programs_by_system=[["PREP001", "PREP002"]],
        copybooks_by_system=[["PREC001", "PREC002"]],
        tables=["PRET001", "PRET002"],
        jobs=["PREJ001"],
        procs=[],
        bms_maps=["PREM001"],
    )
    json_str = names.model_dump_json()
    restored = AllocatedNames.model_validate_json(json_str)
    assert restored == names


# ---------------------------------------------------------------------------
# BusinessRule
# ---------------------------------------------------------------------------


def test_business_rule_round_trip() -> None:
    rule = BusinessRule(
        id="RN-001",
        name="Validación límite",
        description="Verifica límite de crédito",
        condition=RuleCondition(expression="MONTO <= LIMITE", input_fields=["MONTO", "LIMITE"]),
        action=RuleAction(description="Autorizar", error_code=None),
        priority=1,
        regulation_id="LEY-AR-25065",
        parameters={"LIMITE_DEFAULT": "10000"},
    )
    json_str = rule.model_dump_json()
    restored = BusinessRule.model_validate_json(json_str)
    assert restored.id == rule.id
    assert restored.regulation_id == rule.regulation_id
    assert restored.parameters == rule.parameters


# ---------------------------------------------------------------------------
# TableDefinition
# ---------------------------------------------------------------------------


def test_table_definition_round_trip() -> None:
    table = TableDefinition(
        id="t-001",
        physical_name="PRET001",
        schema_name="DBOALT",
        columns=[
            ColumnDefinition(name="ID", db2_type="INTEGER", nullable=False, primary_key=True),
            ColumnDefinition(name="NOMBRE", db2_type="VARCHAR", length=50),
        ],
        primary_keys=["ID"],
    )
    json_str = table.model_dump_json()
    restored = TableDefinition.model_validate_json(json_str)
    assert restored.qualified_name == "DBOALT.PRET001"
    assert len(restored.columns) == 2
    assert restored.columns[0].primary_key is True


# ---------------------------------------------------------------------------
# PackageBlueprint completo mínimo
# ---------------------------------------------------------------------------


def test_package_blueprint_round_trip_minimal() -> None:
    bp = PackageBlueprint(
        id="bp-001",
        run_id="run-001",
        complexity=ComplexityLevel.BAJA,
        unit_name="Préstamos",
        module_code="PRE",
    )
    json_str = bp.model_dump_json()
    restored = PackageBlueprint.model_validate_json(json_str)
    assert restored.id == "bp-001"
    assert restored.complexity == ComplexityLevel.BAJA
    assert restored.module_code == "PRE"
    assert restored.systems == []


def test_package_blueprint_round_trip_with_counts() -> None:
    profile = _REPO.get(ComplexityLevel.BAJA)
    counts, targets = QuantityAllocator(profile, seed=42).allocate()
    names = PhysicalNameAllocator("PRE").allocate(counts)

    programs = [
        ProgramBlueprint(
            id=f"prog-{i}",
            physical_name=names.all_programs[i],
            program_type=ProgramType.BATCH,
            target_loc=targets.loc_by_program[i],
            target_cyclomatic=targets.cyclomatic_by_program[i],
            target_coupling=targets.coupling_by_program[i],
        )
        for i in range(counts.total_programs)
    ]

    systems = [
        SystemBlueprint(
            id=f"sys-{si}",
            physical_name=names.systems[si],
            programs=programs,
        )
        for si in range(counts.num_systems)
    ]

    bp = PackageBlueprint(
        id="bp-test",
        run_id="run-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Préstamos",
        module_code="PRE",
        systems=systems,
        counts=counts,
        metric_targets=targets,
    )

    json_str = bp.model_dump_json()
    restored = PackageBlueprint.model_validate_json(json_str)
    assert restored.counts is not None
    assert restored.counts.num_systems == counts.num_systems
    assert restored.metric_targets is not None
    assert restored.metric_targets.total_programs == targets.total_programs
    assert len(restored.systems) == counts.num_systems


# ---------------------------------------------------------------------------
# Serialización con model_dump
# ---------------------------------------------------------------------------


def test_package_blueprint_model_dump_is_json_serializable() -> None:
    bp = PackageBlueprint(
        id="bp-json",
        run_id="run-json",
        complexity=ComplexityLevel.MEDIA,
        unit_name="Cuentas",
        module_code="CUE",
    )
    d = bp.model_dump(mode="json")
    json_bytes = json.dumps(d)
    assert "bp-json" in json_bytes


# ---------------------------------------------------------------------------
# Serialización de todos los niveles de complejidad (QuantityAllocator)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("level", list(ComplexityLevel))
def test_allocated_counts_round_trip_all_levels(level: ComplexityLevel) -> None:
    profile = _REPO.get(level)
    counts, targets = QuantityAllocator(profile, seed=1).allocate()

    c_json = counts.model_dump_json()
    t_json = targets.model_dump_json()

    assert ArtifactCounts.model_validate_json(c_json) == counts
    assert MetricTargets.model_validate_json(t_json) == targets
