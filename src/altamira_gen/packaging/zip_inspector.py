"""Inspección y validación de ZIPs Altamira con protección ZIP Slip.

ZIP Slip es una vulnerabilidad donde un archivo ZIP contiene rutas relativas con ``..``
que, al extraerse, pueden sobrescribir archivos fuera del directorio destino. Se mitiga
verificando que cada ruta resuelta empiece con el directorio destino (``_safe_arc_name``).

``validate_zip_profile`` evalúa el cumplimiento del perfil a nivel de paquete completo,
no por programa individual. Esto evita falsos PASS cuando los artefactos individuales
parecen válidos pero el conjunto queda fuera del rango de complejidad declarado en el
manifest. La verificación incluye LOC total, total_programas, total_copybooks, total_tablas
y clasificación ciclomática calculada.
"""

from __future__ import annotations

import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from altamira_gen.domain.models import ComplexityLevel
from altamira_gen.metrics.classifier import _LEVEL_ORDER, classify_by_cyclomatic
from altamira_gen.planning.complexity_profiles import ComplexityProfileRepository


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
        sentinel = Path(tempfile.gettempdir()) / "_altamira_zip_sentinel"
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


def validate_zip_profile(zip_path: Path) -> tuple[bool, list[str]]:
    """Parse manifest.xml from ZIP and validate metrics against complexity profile.

    Returns (profile_valid, reasons).
    profile_valid=True only when LOC total, cyclomatic classification and the
    'clasificacion' label in the manifest all match the declared complexity profile.
    """
    reasons: list[str] = []

    if not zip_path.is_file() or not zipfile.is_zipfile(zip_path):
        return False, ["No es un ZIP válido"]

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "manifest.xml" not in zf.namelist():
                return False, ["manifest.xml no encontrado en ZIP"]
            raw = zf.read("manifest.xml")
            root = ET.fromstring(raw)  # noqa: S314 — datos propios generados
    except Exception as exc:
        return False, [f"No se pudo leer manifest.xml: {exc}"]

    meta = root.find("metadata")
    if meta is None:
        return False, ["manifest.xml sin sección <metadata>"]
    complexity_el = meta.find("complejidad")
    if complexity_el is None or not complexity_el.text:
        return False, ["manifest.xml sin campo <complejidad>"]

    complexity_str = complexity_el.text.strip()
    try:
        complexity = ComplexityLevel(complexity_str)
    except ValueError:
        return False, [f"Complejidad desconocida en manifest: {complexity_str!r}"]

    met_el = root.find("metricas")
    if met_el is None:
        return False, [
            f"manifest.xml sin sección <metricas> — no se puede validar perfil {complexity.value}"
        ]

    def _int_tag(el: ET.Element, tag: str) -> int | None:
        child = el.find(tag)
        if child is not None and child.text:
            try:
                return int(child.text.strip())
            except ValueError:
                pass
        return None

    def _float_tag(el: ET.Element, tag: str) -> float | None:
        child = el.find(tag)
        if child is not None and child.text:
            try:
                return float(child.text.strip())
            except ValueError:
                pass
        return None

    total_loc = _int_tag(met_el, "total_loc")
    median_cyc = _float_tag(met_el, "ciclomatica_mediana")
    total_programas = _int_tag(met_el, "total_programas")
    total_copybooks = _int_tag(met_el, "total_copybooks")
    total_tablas = _int_tag(met_el, "total_tablas")
    clasificacion_el = met_el.find("clasificacion")
    clasificacion = (
        clasificacion_el.text.strip()
        if clasificacion_el is not None and clasificacion_el.text
        else None
    )

    profile = ComplexityProfileRepository().get(complexity)
    profile_valid = True

    if total_loc is not None:
        if not profile.loc_system.contains(total_loc):
            profile_valid = False
            reasons.append(
                f"LOC total={total_loc} fuera de "
                f"[{profile.loc_system.min},{profile.loc_system.max}] "
                f"para {complexity.value}"
            )
    else:
        reasons.append("AVISO: total_loc no disponible en manifest")

    if total_programas is not None:
        if not profile.programs_total.contains(total_programas):
            profile_valid = False
            reasons.append(
                f"total_programas={total_programas} fuera de "
                f"[{profile.programs_total.min},{profile.programs_total.max}] "
                f"para {complexity.value}"
            )
    else:
        reasons.append("AVISO: total_programas no disponible en manifest")

    if total_copybooks is not None:
        if not profile.copybooks_total.contains(total_copybooks):
            profile_valid = False
            reasons.append(
                f"total_copybooks={total_copybooks} fuera de "
                f"[{profile.copybooks_total.min},{profile.copybooks_total.max}] "
                f"para {complexity.value}"
            )
    else:
        reasons.append("AVISO: total_copybooks no disponible en manifest")

    if total_tablas is not None:
        if not profile.tables.contains(total_tablas):
            profile_valid = False
            reasons.append(
                f"total_tablas={total_tablas} fuera de "
                f"[{profile.tables.min},{profile.tables.max}] "
                f"para {complexity.value}"
            )
    else:
        reasons.append("AVISO: total_tablas no disponible en manifest")

    if median_cyc is not None:
        cyc_level = classify_by_cyclomatic(int(median_cyc))
        if _LEVEL_ORDER[cyc_level] < _LEVEL_ORDER[complexity]:
            profile_valid = False
            reasons.append(
                f"Ciclomática mediana={median_cyc:.2f} clasifica como {cyc_level.value} "
                f"(requerido >={complexity.value})"
            )

    if clasificacion and clasificacion != complexity.value:
        profile_valid = False
        reasons.append(
            f"Clasificación calculada={clasificacion!r} != solicitada={complexity.value!r}"
        )

    return profile_valid, reasons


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
