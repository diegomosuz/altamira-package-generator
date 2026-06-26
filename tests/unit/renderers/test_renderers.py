"""Pruebas de renderers: COBOL 72 cols, XML bien formado, archivos creados."""

from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.generation.render_coordinator import RenderCoordinator
from altamira_gen.generation.semantic_model import (
    ParagraphSpec,
    ProgramSemanticModel,
    WorkingStorageVar,
)
from altamira_gen.renderers.cobol_renderer import render_cobol
from altamira_gen.renderers.copybook_renderer import render_copybook
from altamira_gen.renderers.dclgen_renderer import render_dclgen
from altamira_gen.renderers.ddl_renderer import render_ddl, render_snapshot
from altamira_gen.renderers.xml_renderer import render_validacion

FIXTURE_BP = Path(__file__).parents[2] / "fixtures" / "blueprints" / "prestamos_baja.json"
FIXTURE_SEM = Path(__file__).parents[2] / "fixtures" / "semantic" / "prestamos_baja"


def _load_bp() -> PackageBlueprint:
    return PackageBlueprint.model_validate_json(FIXTURE_BP.read_text(encoding="utf-8"))


def _simple_pgm() -> ProgramSemanticModel:
    return ProgramSemanticModel(
        program_id="PGM-001",
        physical_name="PREP001",
        program_type="BATCH",
        description="Programa de prueba",
        working_storage=[
            WorkingStorageVar(level=5, name="WS-RC", pic="S9(4) COMP", value="ZEROS")
        ],
        paragraphs=[
            ParagraphSpec(
                name="0000-INICIO",
                logic_lines=["MOVE ZEROS TO WS-RC", "STOP RUN"],
            )
        ],
    )


# ---------------------------------------------------------------------------
# COBOL renderer: límite 72 columnas
# ---------------------------------------------------------------------------


def test_cobol_no_line_exceeds_72(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    for i, line in enumerate(out.read_text(encoding="utf-8").splitlines(), 1):
        assert len(line) <= 72, f"Línea {i} excede 72 cols: {len(line)} chars"


def test_cobol_file_created(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    assert out.exists()


def test_cobol_has_identification_division(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "IDENTIFICATION DIVISION" in content


def test_cobol_has_procedure_division(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "PROCEDURE DIVISION" in content


def test_cobol_has_program_id(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "PREP001" in content


def test_cobol_has_working_storage(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "WORKING-STORAGE SECTION" in content


def test_cobol_has_paragraph(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "0000-INICIO" in content


def test_cobol_with_copybooks_has_copy(tmp_path: Path) -> None:
    pgm = _simple_pgm()
    pgm.copybooks = ["PREC001"]
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "COPY PREC001" in content


def test_cobol_subroutine_has_procedure_using(tmp_path: Path) -> None:
    from altamira_gen.generation.semantic_model import LinkageVar

    pgm = _simple_pgm()
    pgm.program_type = "SUBROUTINE"
    pgm.linkage_section = [
        LinkageVar(level=1, name="LS-INPUT-AREA"),
        LinkageVar(level=5, name="LS-INPUT-KEY", pic="X(10)"),
    ]
    out = tmp_path / "PREP001.cbl"
    render_cobol(pgm, out)
    content = out.read_text(encoding="utf-8")
    assert "PROCEDURE DIVISION" in content
    assert "LS-INPUT-AREA" in content


# ---------------------------------------------------------------------------
# Copybook renderer
# ---------------------------------------------------------------------------


def test_copybook_file_created(tmp_path: Path) -> None:
    bp = _load_bp()
    cb = bp.systems[0].copybooks[0]
    out = tmp_path / f"{cb.physical_name}.cpy"
    render_copybook(cb, out)
    assert out.exists()


def test_copybook_no_line_exceeds_72(tmp_path: Path) -> None:
    bp = _load_bp()
    cb = bp.systems[0].copybooks[0]
    out = tmp_path / f"{cb.physical_name}.cpy"
    render_copybook(cb, out)
    for i, line in enumerate(out.read_text(encoding="utf-8").splitlines(), 1):
        assert len(line) <= 72, f"Línea {i} excede 72 cols"


def test_copybook_has_physical_name(tmp_path: Path) -> None:
    bp = _load_bp()
    cb = bp.systems[0].copybooks[0]
    out = tmp_path / f"{cb.physical_name}.cpy"
    render_copybook(cb, out)
    assert cb.physical_name.upper() in out.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# DCLGEN renderer
# ---------------------------------------------------------------------------


def test_dclgen_file_created(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "DPRET001.cpy"
    render_dclgen(tbl, out)
    assert out.exists()


def test_dclgen_no_line_exceeds_72(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "DPRET001.cpy"
    render_dclgen(tbl, out)
    for i, line in enumerate(out.read_text(encoding="utf-8").splitlines(), 1):
        assert len(line) <= 72, f"Línea {i} excede 72 cols"


def test_dclgen_has_declare_table(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "DPRET001.cpy"
    render_dclgen(tbl, out)
    content = out.read_text(encoding="utf-8")
    assert "DECLARE" in content


# ---------------------------------------------------------------------------
# DDL renderer
# ---------------------------------------------------------------------------


def test_ddl_file_created(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "PRET001.sql"
    render_ddl(tbl, out)
    assert out.exists()


def test_ddl_has_create_table(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "PRET001.sql"
    render_ddl(tbl, out)
    content = out.read_text(encoding="utf-8")
    assert "CREATE TABLE" in content


def test_ddl_has_table_name(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "PRET001.sql"
    render_ddl(tbl, out)
    content = out.read_text(encoding="utf-8")
    assert "PRET001" in content


def test_snapshot_csv_created(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "PRET001.csv"
    render_snapshot(tbl, out, seed=42)
    assert out.exists()


def test_snapshot_csv_has_header(tmp_path: Path) -> None:
    bp = _load_bp()
    tbl = bp.systems[0].tables[0]
    out = tmp_path / "PRET001.csv"
    render_snapshot(tbl, out, seed=42)
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    header = lines[0].upper()
    assert "ID_PRESTAMO" in header


# ---------------------------------------------------------------------------
# XML renderers
# ---------------------------------------------------------------------------


def test_xml_validacion_well_formed(tmp_path: Path) -> None:
    bp = _load_bp()
    rule = next(r for r in bp.rules if r.xml_validation_id)
    out = tmp_path / f"{rule.xml_validation_id}.xml"
    render_validacion(rule, rule.xml_validation_id, out)
    ET.parse(str(out))  # raises if not well-formed


def test_xml_validacion_contains_rule_id(tmp_path: Path) -> None:
    bp = _load_bp()
    rule = next(r for r in bp.rules if r.xml_validation_id)
    out = tmp_path / f"{rule.xml_validation_id}.xml"
    render_validacion(rule, rule.xml_validation_id, out)
    assert rule.id in out.read_text(encoding="utf-8")


def test_xml_bad_content_raises(tmp_path: Path) -> None:
    from altamira_gen.renderers.base import render_xml_checked

    out = tmp_path / "bad.xml"
    with pytest.raises(ValueError):
        render_xml_checked("<unclosed>", out)


# ---------------------------------------------------------------------------
# RenderCoordinator integration
# ---------------------------------------------------------------------------


def test_coordinator_renders_all_cobol(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    cobol_dir = ws / "01-codigo" / "cobol"
    cobol_files = list(cobol_dir.glob("*.cbl"))
    assert len(cobol_files) == 3


def test_coordinator_renders_all_copybooks(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    cb_dir = ws / "01-codigo" / "copybooks"
    assert len(list(cb_dir.glob("*.cpy"))) == 4


def test_coordinator_renders_ddl(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    ddl_dir = ws / "02-parametria" / "ddl"
    assert len(list(ddl_dir.glob("*.sql"))) == 4


def test_coordinator_renders_jcl(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    jcl_dir = ws / "01-codigo" / "jcl"
    assert len(list(jcl_dir.glob("*.jcl"))) == 2


def test_coordinator_renders_controlm(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    ctm_dir = ws / "04-batch" / "controlm"
    assert len(list(ctm_dir.glob("*.xml"))) == 2


def test_coordinator_no_cobol_line_exceeds_72(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    for cbl in (ws / "01-codigo" / "cobol").glob("*.cbl"):
        for i, line in enumerate(cbl.read_text(encoding="utf-8").splitlines(), 1):
            assert len(line) <= 72, f"{cbl.name} línea {i}: {len(line)} cols"


def test_coordinator_all_xml_well_formed(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    for xml_file in ws.rglob("*.xml"):
        ET.parse(str(xml_file))


def test_coordinator_workspace_structure(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    for subdir in ["01-codigo/cobol", "02-parametria/ddl", "03-repositorio/validaciones",
                   "04-batch/controlm"]:
        assert (ws / subdir).is_dir(), f"Directorio esperado: {subdir}"


def test_coordinator_validaciones_xml_generated(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws, fixture_dir=FIXTURE_SEM, seed=42)
    coord.render_all()
    val_dir = ws / "03-repositorio" / "validaciones"
    # prestamos_baja tiene 10 reglas → se genera un VAL XML por cada una
    assert len(list(val_dir.glob("*.xml"))) == 10


def test_coordinator_registry_accessible(tmp_path: Path) -> None:
    bp = _load_bp()
    ws = tmp_path / "workspace"
    coord = RenderCoordinator(bp, ws)
    assert coord.registry is not None
    assert len(coord.registry.all_programs()) == 3
