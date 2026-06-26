"""Pruebas unitarias de ArtifactRegistry."""

from pathlib import Path

import pytest

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.registry.artifact_entry import ArtifactType, dclgen_name, path_for
from altamira_gen.registry.artifact_registry import ArtifactRegistry, RegistryError

FIXTURE = Path(__file__).parents[2] / "fixtures" / "blueprints" / "prestamos_baja.json"


def _load_bp() -> PackageBlueprint:
    return PackageBlueprint.model_validate_json(FIXTURE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# path_for y dclgen_name
# ---------------------------------------------------------------------------


def test_path_for_cobol() -> None:
    assert path_for(ArtifactType.PROGRAM, "PREP001") == "01-codigo/cobol/PREP001.cbl"


def test_path_for_copybook() -> None:
    assert path_for(ArtifactType.COPYBOOK, "PREC001") == "01-codigo/copybooks/PREC001.cpy"


def test_path_for_dclgen() -> None:
    assert path_for(ArtifactType.DCLGEN, "ARDPRE001") == "01-codigo/dclgen/ARDPRE001.dclgen"


def test_path_for_jcl() -> None:
    assert path_for(ArtifactType.JOB, "PREJ001") == "01-codigo/jcl/PREJ001.jcl"


def test_path_for_proc() -> None:
    assert path_for(ArtifactType.PROC, "PROR001") == "01-codigo/procs/PROR001.proc"


def test_path_for_bms() -> None:
    assert path_for(ArtifactType.BMS, "PREM001") == "01-codigo/bms/PREM001.bms"


def test_path_for_table() -> None:
    assert path_for(ArtifactType.TABLE, "PRET001") == "02-parametria/ddl/PRET001.sql"


def test_path_for_validacion() -> None:
    assert (
        path_for(ArtifactType.VALIDACION, "XML-RN-008")
        == "03-repositorio/validaciones/XML-RN-008.xml"
    )


def test_path_for_controlm() -> None:
    assert (
        path_for(ArtifactType.CONTROLM, "CMD_AR_PRE_001")
        == "04-batch/controlm/CMD_AR_PRE_001.xml"
    )


def test_dclgen_name_short() -> None:
    assert dclgen_name("PRET001") == "DPRET001"


def test_dclgen_name_long() -> None:
    assert len(dclgen_name("VERYLONGTABLE")) == 8


def test_dclgen_name_prefix_d() -> None:
    assert dclgen_name("ABC").startswith("D")


# ---------------------------------------------------------------------------
# Construcción desde blueprint
# ---------------------------------------------------------------------------


def test_build_from_fixture() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    assert len(reg) > 0


def test_all_programs_count() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    assert len(reg.all_programs()) == 3


def test_all_tables_count() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    assert len(reg.all_tables()) == 4


def test_all_copybooks_count() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    assert len(reg.all_copybooks()) == 4


def test_all_jobs_count() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    assert len(reg.all_jobs()) == 2


def test_dclgens_generated_for_each_table() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    dclgens = reg.all_of_type(ArtifactType.DCLGEN)
    assert len(dclgens) == 4


def test_validaciones_generated_for_all_rules() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    validaciones = reg.all_of_type(ArtifactType.VALIDACION)
    # Todas las reglas (10) obtienen una VAL-AR-PRE-NNN auto-generada
    assert len(validaciones) == 10


def test_controlm_generated_for_batch_flows() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    ctms = reg.all_of_type(ArtifactType.CONTROLM)
    assert len(ctms) == 2


# ---------------------------------------------------------------------------
# Consultas get*
# ---------------------------------------------------------------------------


def test_get_existing_id() -> None:
    reg = ArtifactRegistry(_load_bp())
    e = reg.get("PGM-001")
    assert e.physical_name == "ARPPRE001"


def test_get_missing_id_raises() -> None:
    reg = ArtifactRegistry(_load_bp())
    with pytest.raises(RegistryError):
        reg.get("PGM-DOES-NOT-EXIST")


def test_get_program_ok() -> None:
    reg = ArtifactRegistry(_load_bp())
    e = reg.get_program("PGM-001")
    assert e.artifact_type == ArtifactType.PROGRAM


def test_get_table_ok() -> None:
    reg = ArtifactRegistry(_load_bp())
    e = reg.get_table("TAB-001")
    assert e.artifact_type == ArtifactType.TABLE


def test_get_copybook_ok() -> None:
    reg = ArtifactRegistry(_load_bp())
    e = reg.get_copybook("CPB-001")
    assert e.artifact_type == ArtifactType.COPYBOOK


def test_get_by_physical_ok() -> None:
    reg = ArtifactRegistry(_load_bp())
    e = reg.get_by_physical("ARPPRE001")
    assert e.logical_id == "PGM-001"


def test_get_by_physical_missing_raises() -> None:
    reg = ArtifactRegistry(_load_bp())
    with pytest.raises(RegistryError):
        reg.get_by_physical("NOSUCHPGM")


def test_dclgen_for_table() -> None:
    reg = ArtifactRegistry(_load_bp())
    dclgen = reg.dclgen_for_table("TAB-001")
    assert dclgen.artifact_type == ArtifactType.DCLGEN
    assert dclgen.physical_name.startswith("ARD")


def test_program_blueprint() -> None:
    reg = ArtifactRegistry(_load_bp())
    pb = reg.program_blueprint("PGM-001")
    assert pb.physical_name == "ARPPRE001"


def test_program_blueprint_missing_raises() -> None:
    reg = ArtifactRegistry(_load_bp())
    with pytest.raises(RegistryError):
        reg.program_blueprint("PGM-MISSING")


# ---------------------------------------------------------------------------
# dependencies_of y rules_for_program
# ---------------------------------------------------------------------------


def test_rules_for_program() -> None:
    reg = ArtifactRegistry(_load_bp())
    rules = reg.rules_for_program("PGM-001")
    assert "RN-001" in rules
    assert len(rules) == 4


def test_dependencies_of_job_has_program() -> None:
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    deps = reg.dependencies_of("JOB-001")
    dep_ids = [d.logical_id for d in deps]
    assert "PGM-001" in dep_ids


# ---------------------------------------------------------------------------
# contains y len
# ---------------------------------------------------------------------------


def test_contains_known_id() -> None:
    reg = ArtifactRegistry(_load_bp())
    assert "PGM-001" in reg


def test_not_contains_unknown_id() -> None:
    reg = ArtifactRegistry(_load_bp())
    assert "PGM-NOPE" not in reg


def test_len_positive() -> None:
    reg = ArtifactRegistry(_load_bp())
    assert len(reg) > 10


# ---------------------------------------------------------------------------
# Externals
# ---------------------------------------------------------------------------


def test_externals_registered() -> None:
    reg = ArtifactRegistry(_load_bp())
    ext_entry = reg.get("EXT-ALTAUDIT")
    assert ext_entry.is_external
    assert ext_entry.artifact_type == ArtifactType.EXTERNAL


def test_external_duplicate_does_not_raise() -> None:
    """Dos dependencias externas con mismo nombre no deben fallar (ambas son externas)."""
    bp = _load_bp()
    reg = ArtifactRegistry(bp)
    # El fixture ya tiene ALTAUDIT declarado — solo debe aparecer una vez como EXT-ALTAUDIT
    assert "EXT-ALTAUDIT" in reg
