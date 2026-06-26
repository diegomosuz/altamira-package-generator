"""Repositorio de perfiles de complejidad cargados desde YAML."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from altamira_gen._paths import CONFIG_DIR
from altamira_gen.domain.models import ComplexityLevel, ComplexityProfile

_DEFAULT_CONFIG_DIR = CONFIG_DIR


class ComplexityProfileRepository:
    """Carga y expone los perfiles de complejidad desde complexity_profiles.yaml."""

    def __init__(self, config_dir: Path | None = None) -> None:
        cfg_dir = config_dir if config_dir is not None else _DEFAULT_CONFIG_DIR
        self._path = cfg_dir / "complexity_profiles.yaml"
        self._profiles: dict[ComplexityLevel, ComplexityProfile] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            raise FileNotFoundError(
                f"Archivo de perfiles de complejidad no encontrado: {self._path}"
            )
        with self._path.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh)

        raw_profiles: dict[str, object] = data.get("profiles", {})
        if not raw_profiles:
            raise ValueError(f"El archivo {self._path} no contiene la clave 'profiles'.")

        for level_str, profile_data in raw_profiles.items():
            try:
                level = ComplexityLevel(level_str)
            except ValueError as exc:
                raise ValueError(
                    f"Nivel de complejidad desconocido en {self._path}: {level_str!r}"
                ) from exc
            try:
                profile = ComplexityProfile.model_validate(profile_data)
            except ValidationError as exc:
                raise ValueError(
                    f"Perfil de complejidad {level_str!r} inválido en {self._path}: {exc}"
                ) from exc
            self._profiles[level] = profile

        missing = [lvl for lvl in ComplexityLevel if lvl not in self._profiles]
        if missing:
            raise ValueError(
                f"Faltan niveles en {self._path}: {[m.value for m in missing]}"
            )

    def get(self, level: ComplexityLevel) -> ComplexityProfile:
        """Retorna el perfil para el nivel dado. Siempre existe si _load() pasó."""
        return self._profiles[level]

    def all_levels(self) -> list[ComplexityLevel]:
        return list(ComplexityLevel)

    def all_profiles(self) -> dict[ComplexityLevel, ComplexityProfile]:
        return dict(self._profiles)
