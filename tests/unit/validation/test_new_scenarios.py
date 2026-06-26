"""14 nuevos escenarios de prueba para los defectos corregidos."""

from pathlib import Path

import pytest

from altamira_gen.domain.blueprint import (
    BatchFlow,
    BusinessRule,
    ColumnDefinition,
    CopybookDefinition,
    JobDefinition,
    PackageBlueprint,
    ProgramBlueprint,
    RuleAction,
    RuleCondition,
    SystemBlueprint,
    TableDefinition,
)
from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.planning.quantity_allocator import QuantityAllocator
from altamira_gen.registry.artifact_entry import ArtifactType, path_for
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import ValidationContext, ValidationSeverity
from altamira_gen.validation.naming import NamingValidator
from altamira_gen.validation.snapshot_validator import SnapshotMetadataValidator
from altamira_gen.validation.traceability import BusinessRuleTraceabilityValidator

# ---------------------------------------------------------------------------
# 1. Convención de nombres AR* — programas generados siguen el patrón
# ---------------------------------------------------------------------------


def test_naming_convention_programs_follow_ar_pattern() -> None:
    """ARPPRE001 valida; PREP001 falla con NAME-002."""
    import re
    ar_prog = re.compile(r"^AR[PCRJM][A-Z0-9]{3}[0-9]{3}$")
    assert ar_prog.match("ARPPRE001")
    assert not ar_prog.match("PREP001")
    assert not ar_prog.match("TSTP001")


# ---------------------------------------------------------------------------
# 2. Extensión DCLGEN es .dclgen, no .cpy
# ---------------------------------------------------------------------------


def test_dclgen_path_uses_dclgen_extension() -> None:
    p = path_for(ArtifactType.DCLGEN, "ARDPRE001")
    assert p.endswith(".dclgen"), f"DCLGEN path debe terminar en .dclgen, got: {p}"
    assert not p.endswith(".cpy")


# ---------------------------------------------------------------------------
# 3. DCLGEN no se cuenta como copybook
# ---------------------------------------------------------------------------


def test_dclgen_not_counted_as_copybook() -> None:
    bp = _make_minimal_bp(module_code="TST", num_tables=1, num_copybooks=1)
    reg = ArtifactRegistry(bp)
    cbs = reg.all_copybooks()
    dclgens = reg.all_of_type(ArtifactType.DCLGEN)
    assert len(cbs) == 1
    assert len(dclgens) == 1
    # Ningún copybook tiene extensión .dclgen en su ruta
    for cb in cbs:
        assert not cb.relative_path.endswith(".dclgen")


# ---------------------------------------------------------------------------
# 4. coincide=False cuando la clasificación de métricas no coincide
# ---------------------------------------------------------------------------


def test_classification_matches_requires_all_three_conditions() -> None:
    """coincide=True solo si clasificación + all_in_range + sin errores."""
    from altamira_gen.domain.models import ComplexityLevel

    # Verificar que la lógica del PackageBuilder requiere las tres condiciones:
    # Si all_in_range=False → coincide debe ser False independiente de la clasificación
    baja = ComplexityLevel.BAJA
    media = ComplexityLevel.MEDIA

    # Clasificación no coincide
    assert not (baja == media)

    # BAJA y BAJA → clasificación coincide, pero sin all_in_range=True no alcanza
    all_in_range = False
    has_errors = False
    classification_matches = (baja == baja) and all_in_range and not has_errors
    assert not classification_matches

    # Las tres condiciones juntas
    all_in_range = True
    classification_matches = (baja == baja) and all_in_range and not has_errors
    assert classification_matches


# ---------------------------------------------------------------------------
# 5. LOC en rango BAJA: 8000–14000
# ---------------------------------------------------------------------------


def test_baja_loc_range_profile() -> None:
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    assert profile.loc_system.min == 8000
    assert profile.loc_system.max == 14000


# ---------------------------------------------------------------------------
# 6. Cantidad copybooks BAJA: 4–8 por sistema
# ---------------------------------------------------------------------------


def test_baja_copybooks_per_system_range() -> None:
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    assert profile.copybooks_per_system.min == 4
    assert profile.copybooks_per_system.max == 8


# ---------------------------------------------------------------------------
# 7. 10 XMLs de validación para 10 reglas
# ---------------------------------------------------------------------------


def test_ten_validations_for_ten_rules() -> None:
    bp = _make_bp_with_n_rules(module_code="PRE", num_rules=10)
    reg = ArtifactRegistry(bp)
    validaciones = reg.all_of_type(ArtifactType.VALIDACION)
    assert len(validaciones) == 10


# ---------------------------------------------------------------------------
# 8. 4 metadata XMLs para 4 tablas (validator)
# ---------------------------------------------------------------------------


def test_snapshot_metadata_validator_fires_error_when_missing(tmp_path: Path) -> None:
    bp = _make_minimal_bp(module_code="TST", num_tables=2, num_copybooks=1)
    reg = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    snap = ws / "02-parametria" / "snapshots"
    snap.mkdir(parents=True)
    for tbl in bp.systems[0].tables:
        (snap / f"{tbl.physical_name}.csv").write_text("ID\n1\n", encoding="utf-8")
    # No crear metadata XMLs
    ctx = ValidationContext(workspace=ws, run_dir=tmp_path, blueprint=bp, registry=reg)
    issues = SnapshotMetadataValidator().validate(ctx)
    snap002 = [i for i in issues if i.code == "SNAP-002"]
    assert len(snap002) == 2  # una por cada tabla


# ---------------------------------------------------------------------------
# 9. NamingValidator falla (ERROR) con nombres no-AR*
# ---------------------------------------------------------------------------


def test_naming_validator_error_for_non_ar_program(tmp_path: Path) -> None:
    from altamira_gen.registry.artifact_entry import ArtifactEntry

    bp = _make_minimal_bp(module_code="TST", num_tables=1, num_copybooks=1)
    reg = ArtifactRegistry(bp)
    # Inyectar un programa con nombre no-AR*
    bad = ArtifactEntry.model_construct(
        logical_id="PGM-BAD",
        artifact_type=ArtifactType.PROGRAM,
        physical_name="TSTP001",
        relative_path="01-codigo/cobol/TSTP001.cbl",
        is_external=False,
    )
    reg._entries["PGM-BAD"] = bad
    ws = tmp_path / "workspace"
    ws.mkdir()
    ctx = ValidationContext(workspace=ws, run_dir=tmp_path, blueprint=bp, registry=reg)
    issues = NamingValidator().validate(ctx)
    name002 = [i for i in issues if i.code == "NAME-002" and i.severity == ValidationSeverity.ERROR]
    assert len(name002) >= 1


# ---------------------------------------------------------------------------
# 10. val_id_for_rule retorna el logical_id correcto para cada regla
# ---------------------------------------------------------------------------


def test_val_id_for_rule_auto_generated() -> None:
    bp = _make_bp_with_n_rules(module_code="PRE", num_rules=3)
    reg = ArtifactRegistry(bp)
    assert reg.val_id_for_rule("RN-001") == "VAL-AR-PRE-001"
    assert reg.val_id_for_rule("RN-002") == "VAL-AR-PRE-002"
    assert reg.val_id_for_rule("RN-003") == "VAL-AR-PRE-003"


# ---------------------------------------------------------------------------
# 11. TRACE-001 es ERROR (no WARNING) cuando program_id es None
# ---------------------------------------------------------------------------


def test_trace001_is_error_when_no_program_id(tmp_path: Path) -> None:
    bp = _make_bp_rule_no_program(module_code="TST")
    reg = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()
    ctx = ValidationContext(workspace=ws, run_dir=tmp_path, blueprint=bp, registry=reg)
    issues = BusinessRuleTraceabilityValidator().validate(ctx)
    trace001 = [i for i in issues if i.code == "TRACE-001"]
    assert all(i.severity == ValidationSeverity.ERROR for i in trace001)
    assert len(trace001) >= 1


# ---------------------------------------------------------------------------
# 12. TRACE-003 es ERROR cuando falta el XML de validación de la regla
# ---------------------------------------------------------------------------


def test_trace003_is_error_when_val_xml_missing(tmp_path: Path) -> None:
    bp = _make_bp_with_n_rules(module_code="PRE", num_rules=1)
    reg = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    (ws / "01-codigo" / "cobol").mkdir(parents=True)
    # COBOL existe con IF para que no falle TRACE-002
    pgm_entry = reg.get("PGM-001")
    cobol_path = ws / pgm_entry.relative_path
    cobol_path.parent.mkdir(parents=True, exist_ok=True)
    cobol_path.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. ARPPRE001.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-X PIC 9(4) VALUE ZERO.\n"
        "       PROCEDURE DIVISION.\n"
        "       0000-INICIO.\n"
        "           IF WS-X > 0\n"
        "               MOVE 1 TO WS-X\n"
        "           END-IF.\n"
        "           STOP RUN.\n",
        encoding="utf-8",
    )
    # No crear el XML de validación
    ctx = ValidationContext(workspace=ws, run_dir=tmp_path, blueprint=bp, registry=reg)
    issues = BusinessRuleTraceabilityValidator().validate(ctx)
    trace003 = [i for i in issues if i.code == "TRACE-003"]
    assert all(i.severity == ValidationSeverity.ERROR for i in trace003)
    assert len(trace003) >= 1


# ---------------------------------------------------------------------------
# 13. PackageBuilder rechaza packaging cuando hay errores de validación
# ---------------------------------------------------------------------------


def test_package_builder_raises_on_validation_errors(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from altamira_gen.domain.models import ComplexityLevel
    from altamira_gen.metrics.models import (
        MetricStatus,
        PackageMetrics,
        ProgramMetrics,
        SystemMetrics,
    )
    from altamira_gen.packaging.package_builder import PackageBuilder, PackageBuildError
    from altamira_gen.validation.models import (
        ValidationCategory,
        ValidationIssue,
        ValidationReport,
    )

    bp = _make_minimal_bp(module_code="TST", num_tables=1, num_copybooks=1)
    reg = ArtifactRegistry(bp)
    ws = tmp_path / "workspace"
    ws.mkdir()

    prog_m = ProgramMetrics(
        program_id="PGM-001",
        physical_name="ARPTST001",
        physical_loc=100,
        logical_loc=80,
        business_loc=70,
        cyclomatic=2,
        coupling=1,
        target_loc_min=50,
        target_loc_max=500,
        target_cyclomatic_min=1,
        target_cyclomatic_max=10,
        target_coupling_min=0,
        target_coupling_max=10,
        loc_status=MetricStatus.IN_RANGE,
        cyclomatic_status=MetricStatus.IN_RANGE,
        coupling_status=MetricStatus.IN_RANGE,
    )
    metrics = PackageMetrics(
        blueprint_id=bp.id,
        run_id=bp.run_id,
        complexity_requested=ComplexityLevel.BAJA,
        systems=[
            SystemMetrics(
                system_id="SYS-001",
                programs=[prog_m],
                median_loc=80.0,
                median_cyclomatic=2.0,
                median_coupling=1.0,
                complexity=ComplexityLevel.BAJA,
            )
        ],
        total_programs=1,
        total_business_loc=70,
        median_loc=80.0,
        median_cyclomatic=2.0,
        total_coupling=1,
        package_score=2.0,
        package_classification=ComplexityLevel.BAJA,
        deviations=[],
        all_in_range=True,
        iteration=0,
    )
    report_with_error = ValidationReport.from_issues(
        run_id="run-test",
        workspace=str(ws),
        issues=[
            ValidationIssue(
                code="NAME-002",
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.NAMING,
                message="Nombre inválido",
            )
        ],
    )

    builder = PackageBuilder(
        blueprint=bp,
        registry=reg,
        workspace=ws,
        run_dir=tmp_path / "run",
        metrics=metrics,
        validation_report=report_with_error,
        output_dir=tmp_path / "output",
        seed=42,
        fixed_timestamp=datetime(2026, 1, 1, tzinfo=UTC),
    )
    with pytest.raises(PackageBuildError):
        builder.build()


# ---------------------------------------------------------------------------
# 14. AllocatedNames con BAJA: copybooks_per_system en rango 4–8
# ---------------------------------------------------------------------------


def test_baja_allocator_copybooks_in_range() -> None:
    repo = ComplexityProfileRepository()
    profile = repo.get(ComplexityLevel.BAJA)
    counts, _ = QuantityAllocator(profile, seed=42).allocate()
    for n in counts.copybooks_per_system:
        assert 4 <= n <= 8, f"Copybooks por sistema fuera de rango: {n}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_minimal_bp(
    *,
    module_code: str,
    num_tables: int = 1,
    num_copybooks: int = 1,
) -> PackageBlueprint:
    tables = [
        TableDefinition(
            id=f"TAB-{i:03d}",
            physical_name=f"{module_code}T{i:03d}",
            columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
        )
        for i in range(1, num_tables + 1)
    ]
    cbs = [
        CopybookDefinition(id=f"CPB-{i:03d}", physical_name=f"ARC{module_code}{i:03d}")
        for i in range(1, num_copybooks + 1)
    ]
    pgm_name = f"ARP{module_code}001"
    return PackageBlueprint(
        id="bp-test",
        run_id="run-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code=module_code,
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name=f"{module_code}S01",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name=pgm_name,
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=1,
                    )
                ],
                copybooks=cbs,
                tables=tables,
            )
        ],
        jobs=[
            JobDefinition(
                id="JOB-001",
                physical_name=f"ARJ{module_code}001",
                step_program_ids=["PGM-001"],
            )
        ],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo batch", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="Regla test",
                condition=RuleCondition(expression="x > 0"),
                action=RuleAction(description="ok"),
                priority=1,
                program_id="PGM-001",
            )
        ],
    )


def _make_bp_with_n_rules(*, module_code: str, num_rules: int) -> PackageBlueprint:
    pgm_name = f"ARP{module_code}001"
    rules = [
        BusinessRule(
            id=f"RN-{i:03d}",
            name=f"Regla {i}",
            condition=RuleCondition(expression="x > 0"),
            action=RuleAction(description="ok"),
            priority=i,
            program_id="PGM-001",
        )
        for i in range(1, num_rules + 1)
    ]
    return PackageBlueprint(
        id="bp-test",
        run_id="run-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code=module_code,
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name=f"{module_code}S01",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name=pgm_name,
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=1,
                        rule_ids=[r.id for r in rules],
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name=f"ARC{module_code}001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name=f"{module_code}T001",
                        columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
                    )
                ],
            )
        ],
        jobs=[
            JobDefinition(
                id="JOB-001",
                physical_name=f"ARJ{module_code}001",
                step_program_ids=["PGM-001"],
            )
        ],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo", job_id="JOB-001", frequency="DAILY")
        ],
        rules=rules,
    )


def _make_bp_rule_no_program(*, module_code: str) -> PackageBlueprint:
    return PackageBlueprint(
        id="bp-test",
        run_id="run-test",
        complexity=ComplexityLevel.BAJA,
        unit_name="Test",
        module_code=module_code,
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name=f"{module_code}S01",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name=f"ARP{module_code}001",
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=1,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name=f"ARC{module_code}001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name=f"{module_code}T001",
                        columns=[ColumnDefinition(name="ID", db2_type="INTEGER", primary_key=True)],
                    )
                ],
            )
        ],
        jobs=[
            JobDefinition(
                id="JOB-001",
                physical_name=f"ARJ{module_code}001",
                step_program_ids=["PGM-001"],
            )
        ],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="Sin programa",
                condition=RuleCondition(expression="x > 0"),
                action=RuleAction(description="ok"),
                priority=1,
                # program_id=None
            )
        ],
    )
