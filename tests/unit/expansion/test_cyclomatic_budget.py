"""12 pruebas del presupuesto ciclomático: LocExpander sin IF, CyclomaticExpander con budget."""

import json
import re
from pathlib import Path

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
from altamira_gen.expansion.cyclomatic_expander import CyclomaticExpander
from altamira_gen.expansion.loc_expander import LocExpander
from altamira_gen.generation.semantic_model import ParagraphSpec, ProgramSemanticModel
from altamira_gen.metrics.classifier import classify_by_cyclomatic
from altamira_gen.metrics.cyclomatic_analyzer import cyclomatic
from altamira_gen.metrics.metrics_engine import MetricsEngine
from altamira_gen.metrics.models import MetricStatus
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.renderers.cobol_renderer import render_cobol
from altamira_gen.validation.metrics_validator import MetricsValidator
from altamira_gen.validation.models import ValidationContext, ValidationSeverity

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _base_model() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="TSTP001",
        program_type="BATCH",
        paragraphs=[ParagraphSpec(name="0000-INICIO")],
    )


def _expanded_cobol_lines(tmp_path: Path, model: ProgramSemanticModel) -> list[str]:
    """Renderiza el modelo y retorna las líneas COBOL como lista."""
    cbl = tmp_path / "TSTP001.cbl"
    render_cobol(model, cbl)
    return cbl.read_text(encoding="utf-8").splitlines()


_BRANCHING_KEYWORDS = re.compile(
    r"\b(IF|EVALUATE|WHEN|PERFORM\s+UNTIL|PERFORM\s+VARYING|SEARCH"
    r"|AT\s+END|INVALID\s+KEY|ON\s+SIZE\s+ERROR)\b",
    re.IGNORECASE,
)

_EXPANSION_VAR_RE = re.compile(r"\bWS-EXP-", re.IGNORECASE)


def _expansion_lines(lines: list[str]) -> list[str]:
    """Devuelve solo las líneas de la PROCEDURE DIVISION que pertenecen a bloques EXP."""
    in_proc = False
    result = []
    for line in lines:
        stripped = line.strip()
        if "PROCEDURE DIVISION" in line.upper():
            in_proc = True
            continue
        if in_proc and _EXPANSION_VAR_RE.search(stripped):
            result.append(stripped)
    return result


def _minimal_blueprint(complexity: ComplexityLevel = ComplexityLevel.BAJA) -> PackageBlueprint:
    return PackageBlueprint(
        id="bp-cyc-budget",
        run_id="run-cyc-budget",
        complexity=complexity,
        unit_name="Test",
        module_code="TST",
        systems=[
            SystemBlueprint(
                id="SYS-001",
                physical_name="TSTSYS",
                programs=[
                    ProgramBlueprint(
                        id="PGM-001",
                        physical_name="TSTP001",
                        program_type="BATCH",
                        target_loc=500,
                        target_cyclomatic=2,
                        target_coupling=2,
                    )
                ],
                copybooks=[CopybookDefinition(id="CPB-001", physical_name="TSTC001")],
                tables=[
                    TableDefinition(
                        id="TAB-001",
                        physical_name="TSTTAB1",
                        columns=[
                            ColumnDefinition(
                                name="ID", db2_type="INTEGER", primary_key=True
                            )
                        ],
                    )
                ],
            )
        ],
        jobs=[JobDefinition(id="JOB-001", physical_name="TSTJ001")],
        batch_flows=[
            BatchFlow(id="BF-001", name="Flujo", job_id="JOB-001", frequency="DAILY")
        ],
        rules=[
            BusinessRule(
                id="RN-001",
                name="Regla test",
                condition=RuleCondition(expression="x > 0"),
                action=RuleAction(description="ok"),
                priority=1,
            )
        ],
    )


# ---------------------------------------------------------------------------
# Tests 1-4: LocExpander no genera sentencias ramificadas
# ---------------------------------------------------------------------------


def test_loc_expander_no_if_statements(tmp_path):
    """Las líneas generadas por LocExpander no deben contener la sentencia IF."""
    model = _base_model()
    LocExpander().expand(model, current_loc=0, target_min=100)
    lines = _expanded_cobol_lines(tmp_path, model)
    exp_lines = _expansion_lines(lines)
    assert exp_lines, "LocExpander debe haber agregado líneas de expansión"
    for line in exp_lines:
        assert not re.search(r"\bIF\b", line, re.IGNORECASE), (
            f"Línea de expansión contiene IF: {line!r}"
        )


def test_loc_expander_no_evaluate_when(tmp_path):
    """Las líneas generadas por LocExpander no deben contener EVALUATE ni WHEN."""
    model = _base_model()
    LocExpander().expand(model, current_loc=0, target_min=100)
    lines = _expanded_cobol_lines(tmp_path, model)
    exp_lines = _expansion_lines(lines)
    for line in exp_lines:
        assert not re.search(r"\b(EVALUATE|WHEN)\b", line, re.IGNORECASE), (
            f"Línea de expansión contiene EVALUATE/WHEN: {line!r}"
        )


def test_loc_expander_no_perform_until_varying(tmp_path):
    """Las líneas de expansión no deben contener PERFORM UNTIL ni PERFORM VARYING."""
    model = _base_model()
    LocExpander().expand(model, current_loc=0, target_min=80)
    lines = _expanded_cobol_lines(tmp_path, model)
    exp_lines = _expansion_lines(lines)
    for line in exp_lines:
        assert not re.search(
            r"\bPERFORM\s+(UNTIL|VARYING)\b", line, re.IGNORECASE
        ), f"Línea de expansión contiene PERFORM UNTIL/VARYING: {line!r}"


def test_loc_expander_no_search_at_end_invalid_key(tmp_path):
    """Las líneas de expansión no deben contener SEARCH, AT END, INVALID KEY ni ON SIZE ERROR."""
    model = _base_model()
    LocExpander().expand(model, current_loc=0, target_min=100)
    lines = _expanded_cobol_lines(tmp_path, model)
    exp_lines = _expansion_lines(lines)
    forbidden = re.compile(
        r"\b(SEARCH|AT\s+END|INVALID\s+KEY|ON\s+SIZE\s+ERROR)\b", re.IGNORECASE
    )
    for line in exp_lines:
        assert not forbidden.search(line), (
            f"Línea de expansión contiene sentencia prohibida: {line!r}"
        )


# ---------------------------------------------------------------------------
# Test 5: LocExpander no incrementa ciclomática
# ---------------------------------------------------------------------------


def test_loc_expander_cyclomatic_unchanged(tmp_path):
    """Después de expandir LOC, la ciclomática del archivo debe permanecer igual a la base."""
    # Modelo base sin expansión — medir ciclomática de referencia
    model_ref = _base_model()
    cbl_ref = tmp_path / "ref.cbl"
    render_cobol(model_ref, cbl_ref)
    cyc_before = cyclomatic(cbl_ref.read_text(encoding="utf-8").splitlines())

    # Mismo modelo con expansión de LOC
    model_exp = _base_model()
    LocExpander().expand(model_exp, current_loc=0, target_min=300)
    cbl_exp = tmp_path / "exp.cbl"
    render_cobol(model_exp, cbl_exp)
    cyc_after = cyclomatic(cbl_exp.read_text(encoding="utf-8").splitlines())

    assert cyc_after == cyc_before, (
        f"LocExpander incrementó la ciclomática de {cyc_before} a {cyc_after}; "
        "no debe usar IF ni otras sentencias ramificadas"
    )


# ---------------------------------------------------------------------------
# Tests 6-7: CyclomaticExpander con budget
# ---------------------------------------------------------------------------


def test_cyclomatic_expander_skips_when_in_range():
    """CyclomaticExpander no debe expandir cuando current_cyclomatic >= target_min."""
    model = _base_model()
    original_ws = len(model.working_storage)
    # current=8, target_min=2, target_max=15 — ya está por encima del mínimo
    CyclomaticExpander().expand(model, current_cyclomatic=8, target_min=2, target_max=15)
    assert len(model.working_storage) == original_ws, (
        "CyclomaticExpander no debe agregar variables cuando current >= target_min"
    )


def test_cyclomatic_expander_respects_target_max():
    """CyclomaticExpander no debe superar target_max al expandir."""
    model = _base_model()
    # current=1, target_min=5, target_max=4 — budget=3, needed=4 → should cap at 3
    CyclomaticExpander().expand(model, current_cyclomatic=1, target_min=5, target_max=4)
    ws_cyc = [v for v in model.working_storage if v.name.startswith("WS-CYC-")]
    # budget = target_max - current = 4 - 1 = 3, so at most 3 blocks added
    assert len(ws_cyc) <= 3, (
        f"CyclomaticExpander agregó {len(ws_cyc)} vars pero el budget permite máximo 3"
    )


# ---------------------------------------------------------------------------
# Tests 8-9: classify_by_cyclomatic
# ---------------------------------------------------------------------------


def test_classify_by_cyclomatic_280_is_muy_alta():
    """Una ciclomática mediana de 280 debe clasificarse como MUY_ALTA."""
    result = classify_by_cyclomatic(280)
    assert result == ComplexityLevel.MUY_ALTA, (
        f"Ciclomática 280 debe ser MUY_ALTA, obtuvo {result.value}"
    )


def test_classify_by_cyclomatic_10_is_baja():
    """Una ciclomática mediana de 10 debe clasificarse como BAJA (≤ 26)."""
    result = classify_by_cyclomatic(10)
    assert result == ComplexityLevel.BAJA, (
        f"Ciclomática 10 debe ser BAJA (umbral 26), obtuvo {result.value}"
    )


# ---------------------------------------------------------------------------
# Test 10: _compute_deviations registra ABOVE para ciclomática
# ---------------------------------------------------------------------------


def test_deviations_include_above_cyclomatic(tmp_path):
    """MetricsEngine._compute_deviations debe incluir desviación ABOVE cuando cyclomatic > max."""
    blueprint = _minimal_blueprint()
    registry = ArtifactRegistry(blueprint)
    profile = ComplexityProfileRepository().get(ComplexityLevel.BAJA)

    # Escribir COBOL con ciclomática muy alta (muchos IF)
    cobol_path = tmp_path / "workspace" / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True, exist_ok=True)
    # 30 IF blocks → cyclomatic = 1 + 30 = 31 > BAJA max (15)
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. TSTP001.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
        "       01  WS-X PIC 9(4) VALUE ZERO.",
        "       PROCEDURE DIVISION.",
        "       0000-INICIO.",
    ]
    for i in range(30):
        lines += [
            f"           IF WS-X EQUAL {i}",
            f"               MOVE {i + 1} TO WS-X",
            "           END-IF",
        ]
    lines.append("           STOP RUN.")
    cobol_path.write_text("\n".join(lines), encoding="utf-8")

    engine = MetricsEngine(blueprint, registry, tmp_path / "workspace", profile)
    metrics = engine.compute()

    above_devs = [d for d in metrics.deviations if d.status == MetricStatus.ABOVE]
    assert len(above_devs) >= 1, (
        "Debe haber al menos una desviación ABOVE cuando cyclomatic > max del perfil"
    )
    cyc_above = [d for d in above_devs if d.metric == "cyclomatic"]
    assert len(cyc_above) >= 1, "La desviación ABOVE debe ser de tipo 'cyclomatic'"
    assert not metrics.all_in_range, (
        "all_in_range debe ser False cuando hay desviaciones ABOVE"
    )


# ---------------------------------------------------------------------------
# Tests 11-12: MetricsValidator emite errores para ciclomática fuera de rango
# ---------------------------------------------------------------------------


def _write_metrics_json(run_dir: Path, current_loc: int) -> None:
    """Escribe un metrics.json mínimo en run_dir."""
    (run_dir / "metrics.json").write_text(
        json.dumps({"total_business_loc": current_loc}), encoding="utf-8"
    )


def test_metrics_validator_cyclo_out_of_range_error(tmp_path):
    """MetricsValidator debe emitir METRIC-CYCLO-OUT-OF-RANGE (ERROR) cuando cyclomatic > max."""
    blueprint = _minimal_blueprint()
    registry = ArtifactRegistry(blueprint)

    # Workspace con COBOL de ciclomática excesiva (31 IFs, max BAJA = 15)
    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. TSTP001.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
        "       01  WS-X PIC 9(4) VALUE ZERO.",
        "       PROCEDURE DIVISION.",
        "       0000-INICIO.",
    ]
    for i in range(30):
        lines += [
            f"           IF WS-X EQUAL {i}",
            f"               MOVE {i + 1} TO WS-X",
            "           END-IF",
        ]
    lines.append("           STOP RUN.")
    cobol_path.write_text("\n".join(lines), encoding="utf-8")

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _write_metrics_json(run_dir, current_loc=100)

    ctx = ValidationContext(
        workspace=ws,
        run_dir=run_dir,
        blueprint=blueprint,
        registry=registry,
        metrics_path=run_dir / "metrics.json",
    )
    issues = MetricsValidator().validate(ctx)

    codes = [i.code for i in issues]
    assert "METRIC-CYCLO-OUT-OF-RANGE" in codes, (
        f"Se esperaba METRIC-CYCLO-OUT-OF-RANGE en {codes}"
    )
    # Debe ser ERROR, no WARNING
    for issue in issues:
        if issue.code == "METRIC-CYCLO-OUT-OF-RANGE":
            assert issue.severity == ValidationSeverity.ERROR, (
                f"METRIC-CYCLO-OUT-OF-RANGE debe ser ERROR, es {issue.severity}"
            )


def test_metrics_validator_classification_mismatch_error(tmp_path):
    """MetricsValidator emite METRIC-CLASSIFICATION-MISMATCH con cyclomatic MUY_ALTA."""
    # Blueprint BAJA pero con ciclomática tan alta que clasifica como MUY_ALTA
    blueprint = _minimal_blueprint(ComplexityLevel.BAJA)
    registry = ArtifactRegistry(blueprint)

    ws = tmp_path / "workspace"
    cobol_path = ws / "01-codigo" / "cobol" / "TSTP001.cbl"
    cobol_path.parent.mkdir(parents=True, exist_ok=True)
    # 200 IFs → cyclomatic = 201 → classify_by_cyclomatic(201) = MUY_ALTA ≠ BAJA
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. TSTP001.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
        "       01  WS-X PIC 9(4) VALUE ZERO.",
        "       PROCEDURE DIVISION.",
        "       0000-INICIO.",
    ]
    for i in range(200):
        lines += [
            f"           IF WS-X EQUAL {i}",
            f"               MOVE {i + 1} TO WS-X",
            "           END-IF",
        ]
    lines.append("           STOP RUN.")
    cobol_path.write_text("\n".join(lines), encoding="utf-8")

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _write_metrics_json(run_dir, current_loc=600)

    ctx = ValidationContext(
        workspace=ws,
        run_dir=run_dir,
        blueprint=blueprint,
        registry=registry,
        metrics_path=run_dir / "metrics.json",
    )
    issues = MetricsValidator().validate(ctx)

    codes = [i.code for i in issues]
    assert "METRIC-CLASSIFICATION-MISMATCH" in codes, (
        f"Se esperaba METRIC-CLASSIFICATION-MISMATCH en {codes}"
    )
    for issue in issues:
        if issue.code == "METRIC-CLASSIFICATION-MISMATCH":
            assert issue.severity == ValidationSeverity.ERROR, (
                f"METRIC-CLASSIFICATION-MISMATCH debe ser ERROR, es {issue.severity}"
            )
