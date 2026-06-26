"""Cálculo SHA-256 incremental para archivos ZIP grandes."""

import hashlib
from pathlib import Path

_CHUNK = 65536


def calculate_sha256(path: Path) -> str:
    """Calcula el SHA-256 de un archivo leyéndolo en chunks para evitar carga completa en RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
