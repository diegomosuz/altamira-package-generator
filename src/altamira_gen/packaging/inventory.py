"""Construcción del inventario del workspace antes del empaquetado."""

from pathlib import Path

from altamira_gen.packaging.result_models import LayerInventory, WorkspaceInventory
from altamira_gen.registry.artifact_entry import ArtifactType
from altamira_gen.registry.artifact_registry import ArtifactRegistry

_LAYERS = [
    "01-codigo",
    "02-parametria",
    "03-repositorio",
    "04-batch",
]

_IGNORED_RELATIVE_PATHS = frozenset({"manifest.xml"})


class WorkspaceInventoryBuilder:
    """Escanea el workspace y produce un inventario de archivos por capa."""

    def __init__(self, workspace: Path, registry: ArtifactRegistry) -> None:
        self._ws = workspace
        self._registry = registry

    def build(self) -> WorkspaceInventory:
        layers: list[LayerInventory] = []
        all_relative: set[str] = set()

        for layer_name in _LAYERS:
            layer_path = self._ws / layer_name
            if not layer_path.exists():
                layers.append(LayerInventory(name=layer_name, file_count=0, total_bytes=0))
                continue
            files = [f for f in layer_path.rglob("*") if f.is_file()]
            total_bytes = sum(f.stat().st_size for f in files)
            for f in files:
                rel = f.relative_to(self._ws).as_posix()
                all_relative.add(rel)
            layers.append(
                LayerInventory(
                    name=layer_name,
                    file_count=len(files),
                    total_bytes=total_bytes,
                )
            )

        # Archivos en el workspace (incluyendo manifest.xml si existe)
        all_relative.update(
            f.relative_to(self._ws).as_posix()
            for f in self._ws.iterdir()
            if f.is_file()
        )
        all_relative -= _IGNORED_RELATIVE_PATHS

        # Archivos registrados no externos
        registered_paths = {
            e.relative_path
            for e in self._registry.all_entries()
            if e.artifact_type != ArtifactType.EXTERNAL
        }

        unregistered = sorted(all_relative - registered_paths)
        missing = sorted(
            path
            for path in registered_paths
            if path not in all_relative and not (self._ws / path).exists()
        )

        total_files = sum(layer.file_count for layer in layers)
        total_bytes = sum(layer.total_bytes for layer in layers)

        return WorkspaceInventory(
            layers=layers,
            total_files=total_files,
            total_bytes=total_bytes,
            unregistered_files=unregistered,
            missing_registered_files=missing,
        )
