"""Catálogo de referencias regulatorias con validación de existencia."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from altamira_gen._paths import CONFIG_DIR
from altamira_gen.domain.models import RegulationRef

_DEFAULT_CONFIG_DIR = CONFIG_DIR


class RegulatoryCatalog:
    """Carga y expone las referencias regulatorias desde regulations_catalog.yaml.

    El LLM solo puede referenciar IDs presentes en este catálogo.
    """

    def __init__(self, config_dir: Path | None = None) -> None:
        cfg_dir = config_dir if config_dir is not None else _DEFAULT_CONFIG_DIR
        self._path = cfg_dir / "regulations_catalog.yaml"
        self._by_id: dict[str, RegulationRef] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            raise FileNotFoundError(
                f"Catálogo regulatorio no encontrado: {self._path}"
            )
        with self._path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh)

        raw_regs: list[object] = data.get("regulations", [])
        if not raw_regs:
            raise ValueError(f"El archivo {self._path} no contiene la clave 'regulations'.")

        for raw in raw_regs:
            try:
                ref = RegulationRef.model_validate(raw)
            except ValidationError as exc:
                raise ValueError(
                    f"Referencia regulatoria inválida en {self._path}: {exc}"
                ) from exc
            if ref.id in self._by_id:
                raise ValueError(
                    f"ID regulatorio duplicado en {self._path}: {ref.id!r}"
                )
            self._by_id[ref.id] = ref

    def get(self, regulation_id: str) -> RegulationRef | None:
        """Retorna la referencia regulatoria o None si no existe."""
        return self._by_id.get(regulation_id)

    def validate_id(self, regulation_id: str) -> RegulationRef:
        """Retorna la referencia o lanza ValueError si no existe en el catálogo."""
        ref = self.get(regulation_id)
        if ref is None:
            raise ValueError(
                f"Regulación {regulation_id!r} no existe en el catálogo. "
                "Solo se permiten referencias presentes en regulations_catalog.yaml."
            )
        return ref

    def all_ids(self) -> set[str]:
        return set(self._by_id.keys())

    def all_refs(self) -> list[RegulationRef]:
        return list(self._by_id.values())

    def __contains__(self, regulation_id: str) -> bool:
        return regulation_id in self._by_id
