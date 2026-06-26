"""Inspección y validación de ZIPs Altamira con protección ZIP Slip."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET


@dataclass
class ZipEntry:
    arc_name: str
    size: int
    compress_size: int


@dataclass
class ZipInspectResult:
    zip_path: Path
    manifest_present: bool
    manifest_valid_xml: bool
    entries: list[ZipEntry] = field(default_factory=list)
    total_uncompressed: int = 0
    total_compressed: int = 0
    manifest_metadata: dict[str, str] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return self.manifest_present and self.manifest_valid_xml and not self.issues


class ZipSlipError(Exception):
    """Intento de path traversal detectado en el ZIP."""


def _safe_arc_name(arc_name: str, base: Path) -> Path:
    """Verifica que la ruta del ZIP no escape de base (ZIP Slip protection)."""
    resolved = (base / arc_name).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise ZipSlipError(f"Path traversal detectado: {arc_name!r}")
    return resolved


def inspect_zip(zip_path: Path) -> ZipInspectResult:
    """Lee el ZIP y devuelve su inventario sin extraer al disco."""
    result = ZipInspectResult(
        zip_path=zip_path,
        manifest_present=False,
        manifest_valid_xml=False,
    )

    if not zip_path.is_file():
        result.issues.append(f"Archivo no encontrado: {zip_path}")
        return result

    if not zipfile.is_zipfile(zip_path):
        result.issues.append("El archivo no es un ZIP válido.")
        return result

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())

        # Verificar ZIP Slip en todos los nombres
        sentinel = Path("/tmp/_altamira_inspect")
        for name in names:
            try:
                _safe_arc_name(name, sentinel)
            except ZipSlipError as exc:
                result.issues.append(str(exc))

        result.manifest_present = "manifest.xml" in names

        for info in zf.infolist():
            result.entries.append(
                ZipEntry(
                    arc_name=info.filename,
                    size=info.file_size,
                    compress_size=info.compress_size,
                )
            )
            result.total_uncompressed += info.file_size
            result.total_compressed += info.compress_size

        if result.manifest_present:
            try:
                raw = zf.read("manifest.xml")
                root = ET.fromstring(raw)  # noqa: S314 — datos propios generados
                result.manifest_valid_xml = True
                meta = root.find("metadata")
                if meta is not None:
                    for child in meta:
                        result.manifest_metadata[child.tag] = child.text or ""
            except ET.ParseError as exc:
                result.issues.append(f"manifest.xml no es XML válido: {exc}")

    return result


def extract_zip_safe(zip_path: Path, dest: Path) -> list[str]:
    """Extrae el ZIP en dest con protección ZIP Slip. Devuelve lista de rutas extraídas."""
    dest.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []

    if not zipfile.is_zipfile(zip_path):
        raise ValueError(f"No es un ZIP válido: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            target = _safe_arc_name(info.filename, dest)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(info.filename))
                extracted.append(info.filename)

    return extracted
