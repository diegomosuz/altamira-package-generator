"""Pruebas del FunctionalUnitCatalog y la derivación de códigos de módulo."""

import pytest
import yaml

from altamira_gen.domain.models import FunctionalUnit
from altamira_gen.planning.unit_catalog import FunctionalUnitCatalog, derive_module_code

# ---------------------------------------------------------------------------
# Carga básica
# ---------------------------------------------------------------------------


def test_catalog_loads_minimum_16_units() -> None:
    cat = FunctionalUnitCatalog()
    assert len(cat.all_units()) >= 16


def test_catalog_includes_prestamos() -> None:
    cat = FunctionalUnitCatalog()
    unit = cat.find_by_name("Préstamos")
    assert unit is not None
    assert unit.module_code == "PRE"


def test_catalog_includes_all_expected_units() -> None:
    cat = FunctionalUnitCatalog()
    expected_names = [
        "Préstamos", "Cuentas", "Cajas", "Tarjetas de Crédito", "Inversiones",
        "Seguros", "Pagos", "Tesorería", "Créditos", "Compliance",
        "Riesgos", "Operaciones", "Hipotecas", "Comercio Exterior",
        "Recursos Humanos", "Contabilidad",
    ]
    for name in expected_names:
        assert cat.find_by_name(name) is not None, f"Unidad no encontrada: {name!r}"


def test_all_module_codes_are_unique() -> None:
    cat = FunctionalUnitCatalog()
    codes = [u.module_code for u in cat.all_units()]
    assert len(codes) == len(set(codes)), "Existen códigos de módulo duplicados"


def test_all_module_codes_are_valid_format() -> None:
    cat = FunctionalUnitCatalog()
    import re
    pattern = re.compile(r"^[A-Z0-9]{3}$")
    for unit in cat.all_units():
        assert pattern.match(unit.module_code), (
            f"Código inválido {unit.module_code!r} para unidad {unit.name!r}"
        )


# ---------------------------------------------------------------------------
# Búsqueda
# ---------------------------------------------------------------------------


def test_find_by_name_case_insensitive() -> None:
    cat = FunctionalUnitCatalog()
    assert cat.find_by_name("préstamos") is not None
    assert cat.find_by_name("PRÉSTAMOS") is not None
    assert cat.find_by_name("Préstamos") is not None


def test_find_by_name_strips_whitespace() -> None:
    cat = FunctionalUnitCatalog()
    assert cat.find_by_name("  Cuentas  ") is not None


def test_find_by_name_unknown_returns_none() -> None:
    cat = FunctionalUnitCatalog()
    assert cat.find_by_name("UnidadInexistente") is None


def test_find_by_code_existing() -> None:
    cat = FunctionalUnitCatalog()
    unit = cat.find_by_code("CAJ")
    assert unit is not None
    assert unit.name == "Cajas"


def test_find_by_code_unknown_returns_none() -> None:
    cat = FunctionalUnitCatalog()
    assert cat.find_by_code("ZZZ") is None


# ---------------------------------------------------------------------------
# resolve_module_code
# ---------------------------------------------------------------------------


def test_resolve_explicit_code_has_priority() -> None:
    cat = FunctionalUnitCatalog()
    code = cat.resolve_module_code("Préstamos", explicit_code="XYZ")
    assert code == "XYZ"


def test_resolve_catalog_code_when_no_explicit() -> None:
    cat = FunctionalUnitCatalog()
    code = cat.resolve_module_code("Tarjetas")
    assert code == "TAR"


def test_resolve_derived_code_for_unknown_unit() -> None:
    cat = FunctionalUnitCatalog()
    code = cat.resolve_module_code("MiUnidadNueva")
    assert len(code) == 3
    assert code.isupper()


def test_is_in_catalog_true() -> None:
    cat = FunctionalUnitCatalog()
    assert cat.is_in_catalog("Cuentas")


def test_is_in_catalog_false() -> None:
    cat = FunctionalUnitCatalog()
    assert not cat.is_in_catalog("Desconocida")


# ---------------------------------------------------------------------------
# derive_module_code
# ---------------------------------------------------------------------------


def test_derive_module_code_basic() -> None:
    assert derive_module_code("Préstamos") == "PRE"
    assert derive_module_code("Cuentas") == "CUE"
    assert derive_module_code("Cajas") == "CAJ"


def test_derive_module_code_removes_accents() -> None:
    code = derive_module_code("Inversión")
    assert code == "INV"


def test_derive_module_code_always_3_chars() -> None:
    for name in ["AB", "A", "", "X"]:
        code = derive_module_code(name)
        assert len(code) == 3


def test_derive_module_code_is_deterministic() -> None:
    name = "Tesorería"
    assert derive_module_code(name) == derive_module_code(name)


def test_derive_module_code_uppercase() -> None:
    code = derive_module_code("pagos")
    assert code == code.upper()


# ---------------------------------------------------------------------------
# Errores de catálogo
# ---------------------------------------------------------------------------


def test_missing_file_raises(tmp_path: "pytest.TempPathFactory") -> None:
    with pytest.raises(FileNotFoundError):
        FunctionalUnitCatalog(config_dir=tmp_path)


def test_duplicate_name_raises(tmp_path: "pytest.TempPathFactory") -> None:
    content = {
        "units": [
            {"name": "Pagos", "module_code": "PAG", "description": "d", "domain": "x"},
            {"name": "Pagos", "module_code": "PXX", "description": "d", "domain": "x"},
        ]
    }
    (tmp_path / "unit_modules.yaml").write_text(yaml.dump(content), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicado"):
        FunctionalUnitCatalog(config_dir=tmp_path)


def test_duplicate_code_raises(tmp_path: "pytest.TempPathFactory") -> None:
    content = {
        "units": [
            {"name": "Uno", "module_code": "PAG", "description": "d", "domain": "x"},
            {"name": "Dos", "module_code": "PAG", "description": "d", "domain": "x"},
        ]
    }
    (tmp_path / "unit_modules.yaml").write_text(yaml.dump(content), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicado"):
        FunctionalUnitCatalog(config_dir=tmp_path)


# ---------------------------------------------------------------------------
# Modelo FunctionalUnit
# ---------------------------------------------------------------------------


def test_functional_unit_model_validates() -> None:
    unit = FunctionalUnit(
        name="Test",
        module_code="TST",
        description="Descripción de prueba",
        domain="Banca",
    )
    assert unit.module_code == "TST"


def test_functional_unit_rejects_invalid_code() -> None:
    with pytest.raises(Exception):
        FunctionalUnit(name="Test", module_code="TS")  # solo 2 chars


def test_functional_unit_rejects_lowercase_code() -> None:
    with pytest.raises(Exception):
        FunctionalUnit(name="Test", module_code="tst")
