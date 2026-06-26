"""Catálogo de unidades funcionales y derivación determinística de códigos de módulo."""

import unicodedata
from pathlib import Path

import yaml
from pydantic import ValidationError

from altamira_gen._paths import CONFIG_DIR
from altamira_gen.domain.models import FunctionalUnit

_DEFAULT_CONFIG_DIR = CONFIG_DIR


def derive_module_code(unit_name: str) -> str:
    """Deriva un código de módulo de 3 chars [A-Z] a partir del nombre de la unidad.

    El resultado es determinístico: mismo nombre → mismo código.
    Se elimina acentuación y se toman los 3 primeros caracteres alfabéticos en mayúsculas.
    Si el nombre tiene menos de 3 caracteres alfabéticos se rellena con 'X'.
    """
    nfd = unicodedata.normalize("NFD", unit_name)
    no_accents = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    alpha = "".join(c for c in no_accents.upper() if c.isalpha() and c.isascii())
    if len(alpha) >= 3:
        return alpha[:3]
    return (alpha + "XXX")[:3]


class FunctionalUnitCatalog:
    """Carga y expone las unidades funcionales desde unit_modules.yaml."""

    def __init__(self, config_dir: Path | None = None) -> None:
        cfg_dir = config_dir if config_dir is not None else _DEFAULT_CONFIG_DIR
        self._path = cfg_dir / "unit_modules.yaml"
        self._by_name: dict[str, FunctionalUnit] = {}
        self._by_code: dict[str, FunctionalUnit] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            raise FileNotFoundError(
                f"Catálogo de unidades funcionales no encontrado: {self._path}"
            )
        with self._path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh)

        raw_units: list[object] = data.get("units", [])
        if not raw_units:
            raise ValueError(f"El archivo {self._path} no contiene la clave 'units'.")

        for raw in raw_units:
            try:
                unit = FunctionalUnit.model_validate(raw)
            except ValidationError as exc:
                raise ValueError(
                    f"Entrada inválida en {self._path}: {exc}"
                ) from exc
            name_key = unit.name.strip().lower()
            if name_key in self._by_name:
                raise ValueError(
                    f"Nombre de unidad duplicado en {self._path}: {unit.name!r}"
                )
            if unit.module_code in self._by_code:
                raise ValueError(
                    f"Código de módulo duplicado en {self._path}: {unit.module_code!r}"
                )
            self._by_name[name_key] = unit
            self._by_code[unit.module_code] = unit

    def find_by_name(self, name: str) -> FunctionalUnit | None:
        """Busca una unidad por nombre (insensible a mayúsculas y espacios extremos)."""
        return self._by_name.get(name.strip().lower())

    def find_by_code(self, code: str) -> FunctionalUnit | None:
        """Busca una unidad por código de módulo."""
        return self._by_code.get(code.upper())

    def all_units(self) -> list[FunctionalUnit]:
        return list(self._by_name.values())

    def all_codes(self) -> set[str]:
        return set(self._by_code.keys())

    def resolve_module_code(self, unit_name: str, explicit_code: str | None = None) -> str:
        """Resuelve el código de módulo para una unidad.

        Prioridad:
        1. explicit_code si se suministró.
        2. Código del catálogo si existe la unidad.
        3. Código derivado determinísticamente.
        Detecta colisiones con unidades ya en el catálogo.
        """
        if explicit_code is not None:
            return explicit_code.upper()

        unit = self.find_by_name(unit_name)
        if unit is not None:
            return unit.module_code

        derived = derive_module_code(unit_name)
        return derived

    def is_in_catalog(self, unit_name: str) -> bool:
        return self.find_by_name(unit_name) is not None
