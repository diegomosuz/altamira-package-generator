"""Construcción del manifest.xml del paquete Altamira.

El manifest es el índice verificable del paquete: incluye metadatos de la generación,
inventario de artefactos, métricas calculadas y el SHA-256 del ZIP.

Las métricas que aparecen en el manifest (LOC, ciclomática, acoplamiento) se toman
siempre de ``PackageMetrics``, que deriva de analizar los archivos COBOL reales en disco,
nunca de valores declarados por el LLM. Esto garantiza que el manifest refleja lo que
realmente está en el paquete, no lo que el modelo afirmó haber generado.
"""

from __future__ import annotations

import importlib.metadata
from datetime import UTC, datetime
from pathlib import Path
from xml.dom import minidom
from xml.etree import ElementTree as ET

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.metrics.models import PackageMetrics
from altamira_gen.packaging.result_models import WorkspaceInventory
from altamira_gen.validation.models import ValidationReport


def _generator_version() -> str:
    try:
        return importlib.metadata.version("altamira-gen")
    except importlib.metadata.PackageNotFoundError:
        return "dev"


class ManifestBuilder:
    """Construye el manifest.xml que encabeza el paquete ZIP.

    El manifest XML incluye cuatro secciones principales:
    - ``metadata``: identificación de la ejecución (run_id, seed, complejidad, unidad).
    - ``metricas``: LOC total, ciclomática mediana, acoplamiento, clasificación calculada.
    - ``inventario``: conteo y peso de archivos por capa del ZIP.
    - ``integridad``: SHA-256 del ZIP, agregado en la segunda pasada por ``PackageBuilder``.
    """

    def __init__(
        self,
        blueprint: PackageBlueprint,
        metrics: PackageMetrics,
        inventory: WorkspaceInventory,
        validation_report: ValidationReport,
        seed: int,
        zip_filename: str = "",
        zip_sha256: str = "",
    ) -> None:
        self._bp = blueprint
        self._metrics = metrics
        self._inventory = inventory
        self._report = validation_report
        self._seed = seed
        self._zip_filename = zip_filename
        self._zip_sha256 = zip_sha256

    def build(self) -> ET.Element:
        root = ET.Element("paquete")

        # --- metadata ---
        meta = ET.SubElement(root, "metadata")
        _tag(meta, "run_id", self._bp.run_id)
        _tag(meta, "generado_en", datetime.now(UTC).isoformat())
        _tag(meta, "complejidad", self._bp.complexity.value)
        _tag(meta, "unidad", self._bp.unit_name)
        _tag(meta, "modulo", self._bp.module_code)
        _tag(meta, "version_generador", _generator_version())
        _tag(meta, "seed", str(self._seed))
        if self._zip_filename:
            _tag(meta, "zip_filename", self._zip_filename)

        # --- sistemas ---
        sistemas_el = ET.SubElement(root, "sistemas")
        for sys_bp in self._bp.systems:
            sys_el = ET.SubElement(
                sistemas_el, "sistema", id=sys_bp.id, nombre=sys_bp.physical_name
            )
            if sys_bp.description:
                sys_el.set("descripcion", sys_bp.description)

            progs_el = ET.SubElement(sys_el, "programas")
            for prog in sys_bp.programs:
                prog_el = ET.SubElement(
                    progs_el,
                    "programa",
                    id=prog.id,
                    nombre=prog.physical_name,
                    tipo=prog.program_type.value,
                )
                # Métricas del programa si disponibles
                prog_metrics = next(
                    (
                        pm
                        for sm in self._metrics.systems
                        for pm in sm.programs
                        if pm.program_id == prog.id
                    ),
                    None,
                )
                if prog_metrics is not None:
                    prog_el.set("loc", str(prog_metrics.business_loc))
                    prog_el.set("ciclomatica", str(prog_metrics.cyclomatic))
                    prog_el.set("acoplamiento", str(prog_metrics.coupling))

            if sys_bp.copybooks:
                cpbs_el = ET.SubElement(sys_el, "copybooks")
                for cpb in sys_bp.copybooks:
                    ET.SubElement(cpbs_el, "copybook", id=cpb.id, nombre=cpb.physical_name)

            if sys_bp.tables:
                tabs_el = ET.SubElement(sys_el, "tablas")
                for tbl in sys_bp.tables:
                    ET.SubElement(
                        tabs_el,
                        "tabla",
                        id=tbl.id,
                        nombre=tbl.physical_name,
                        esquema=tbl.schema_name,
                    )

        # --- jobs ---
        if self._bp.jobs:
            jobs_el = ET.SubElement(root, "jobs")
            for job in self._bp.jobs:
                ET.SubElement(jobs_el, "job", id=job.id, nombre=job.physical_name)

        # --- reglas ---
        if self._bp.rules:
            rules_el = ET.SubElement(root, "reglas")
            for rule in self._bp.rules:
                rule_el = ET.SubElement(
                    rules_el, "regla", id=rule.id, nombre=rule.name, prioridad=str(rule.priority)
                )
                if rule.program_id:
                    rule_el.set("programa_id", rule.program_id)
                if rule.paragraph:
                    rule_el.set("parrafo", rule.paragraph)
                if rule.regulation_id:
                    rule_el.set("regulacion", rule.regulation_id)

        # --- metricas ---
        met_el = ET.SubElement(root, "metricas")
        _tag(met_el, "total_loc", str(self._metrics.total_business_loc))
        _tag(met_el, "ciclomatica_mediana", f"{self._metrics.median_cyclomatic:.2f}")
        _tag(met_el, "acoplamiento_total", str(self._metrics.total_coupling))
        _tag(met_el, "total_programas", str(self._metrics.total_programs))
        total_cpb = sum(len(s.copybooks) for s in self._bp.systems)
        total_tab = sum(len(s.tables) for s in self._bp.systems)
        _tag(met_el, "total_copybooks", str(total_cpb))
        _tag(met_el, "total_tablas", str(total_tab))
        _tag(met_el, "clasificacion", self._metrics.package_classification.value)

        # --- inventario ---
        inv_el = ET.SubElement(root, "inventario")
        _tag(inv_el, "total_archivos", str(self._inventory.total_files))
        _tag(inv_el, "total_bytes", str(self._inventory.total_bytes))
        capas_el = ET.SubElement(inv_el, "capas")
        for layer in self._inventory.layers:
            ET.SubElement(
                capas_el,
                "capa",
                nombre=layer.name,
                archivos=str(layer.file_count),
                bytes=str(layer.total_bytes),
            )

        # --- validacion ---
        val_el = ET.SubElement(root, "validacion")
        _tag(val_el, "errores", str(self._report.error_count))
        _tag(val_el, "warnings", str(self._report.warning_count))
        _tag(val_el, "puede_empaquetar", "true" if not self._report.has_errors else "false")

        # --- integridad ---
        if self._zip_sha256:
            integ_el = ET.SubElement(root, "integridad")
            sha_el = ET.SubElement(integ_el, "sha256")
            sha_el.text = self._zip_sha256
            if self._zip_filename:
                sha_el.set("archivo", self._zip_filename)

        return root

    def write(self, path: Path) -> None:
        """Serializa el manifest.xml al disco con indentación y declaración XML."""
        root = self.build()
        raw = ET.tostring(root, encoding="unicode")
        pretty = minidom.parseString(raw).toprettyxml(indent="  ", encoding=None)
        # toprettyxml agrega su propia declaración XML — la eliminamos para poner la nuestra
        lines = pretty.splitlines()
        if lines and lines[0].startswith("<?xml"):
            lines[0] = '<?xml version="1.0" encoding="UTF-8"?>'
        path.write_text("\n".join(lines), encoding="utf-8")


def _tag(parent: ET.Element, tag: str, text: str) -> ET.Element:
    el = ET.SubElement(parent, tag)
    el.text = text
    return el
