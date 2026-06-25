"""Pruebas del RegulatoryCatalog."""

import pytest
import yaml

from altamira_gen.domain.models import RegulationRef
from altamira_gen.planning.regulations import RegulatoryCatalog

# ---------------------------------------------------------------------------
# Carga básica
# ---------------------------------------------------------------------------


def test_catalog_loads_successfully() -> None:
    cat = RegulatoryCatalog()
    assert len(cat.all_refs()) >= 8


def test_catalog_contains_expected_ids() -> None:
    cat = RegulatoryCatalog()
    expected = ["LEY-AR-25065", "LEY-AR-25246", "PCI-DSS-4", "ISO-27001-2022", "BCBS-189"]
    for reg_id in expected:
        assert reg_id in cat, f"ID {reg_id!r} no encontrado en el catálogo"


def test_all_refs_have_required_fields() -> None:
    cat = RegulatoryCatalog()
    for ref in cat.all_refs():
        assert ref.id
        assert ref.title
        assert ref.authority


def test_all_ids_are_unique() -> None:
    cat = RegulatoryCatalog()
    ids = [r.id for r in cat.all_refs()]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------------------
# Búsqueda y validación
# ---------------------------------------------------------------------------


def test_get_existing_returns_ref() -> None:
    cat = RegulatoryCatalog()
    ref = cat.get("PCI-DSS-4")
    assert ref is not None
    assert ref.id == "PCI-DSS-4"


def test_get_nonexistent_returns_none() -> None:
    cat = RegulatoryCatalog()
    assert cat.get("NORMA-INEXISTENTE") is None


def test_validate_id_existing_returns_ref() -> None:
    cat = RegulatoryCatalog()
    ref = cat.validate_id("FATF-R10")
    assert isinstance(ref, RegulationRef)


def test_validate_id_nonexistent_raises() -> None:
    cat = RegulatoryCatalog()
    with pytest.raises(ValueError, match="no existe en el catálogo"):
        cat.validate_id("INVENTADO-123")


def test_contains_operator() -> None:
    cat = RegulatoryCatalog()
    assert "LEY-AR-25246" in cat
    assert "NO-EXISTE" not in cat


def test_all_ids_returns_set() -> None:
    cat = RegulatoryCatalog()
    ids = cat.all_ids()
    assert isinstance(ids, set)
    assert len(ids) >= 8


# ---------------------------------------------------------------------------
# Errores
# ---------------------------------------------------------------------------


def test_missing_file_raises(tmp_path: "pytest.TempPathFactory") -> None:
    with pytest.raises(FileNotFoundError, match="no encontrado"):
        RegulatoryCatalog(config_dir=tmp_path)


def test_empty_catalog_raises(tmp_path: "pytest.TempPathFactory") -> None:
    (tmp_path / "regulations_catalog.yaml").write_text(
        "regulations: []\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="'regulations'"):
        RegulatoryCatalog(config_dir=tmp_path)


def test_duplicate_id_raises(tmp_path: "pytest.TempPathFactory") -> None:
    content = {
        "regulations": [
            {"id": "DUP-001", "title": "T1", "authority": "A"},
            {"id": "DUP-001", "title": "T2", "authority": "B"},
        ]
    }
    (tmp_path / "regulations_catalog.yaml").write_text(yaml.dump(content), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicado"):
        RegulatoryCatalog(config_dir=tmp_path)


# ---------------------------------------------------------------------------
# Modelo RegulationRef
# ---------------------------------------------------------------------------


def test_regulation_ref_model_validates() -> None:
    ref = RegulationRef(
        id="TST-001",
        title="Norma de prueba",
        authority="Organismo Test",
        jurisdiction="Internacional",
        year=2023,
        description="Descripción de prueba.",
    )
    assert ref.id == "TST-001"


def test_regulation_ref_optional_fields() -> None:
    ref = RegulationRef(id="MIN-001", title="Mínima", authority="Auth")
    assert ref.jurisdiction == ""
    assert ref.year is None
    assert ref.description == ""
