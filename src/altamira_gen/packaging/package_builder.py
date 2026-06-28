"""Construcción atómica del ZIP final del paquete Altamira.

Desarrollado por el equipo AI Factory Argentina de PwC.

El ZIP se construye en dos pasadas para incluir el SHA-256 en el manifest:
1. Primera pasada: escribir ZIP temporal con manifest sin SHA-256.
2. Calcular SHA-256 del ZIP temporal.
3. Segunda pasada: reescribir el ZIP con el manifest que contiene el SHA-256 correcto.
4. Renombrar atómicamente el temporal al nombre final (``os.replace``).

Esta secuencia garantiza que el ZIP final siempre contiene el SHA-256 de sí mismo y que
no se puede leer un ZIP a medio escribir en caso de fallo.
"""

from __future__ import annotations

import os
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from altamira_gen.domain.blueprint import PackageBlueprint
from altamira_gen.metrics.models import PackageMetrics
from altamira_gen.packaging.inventory import WorkspaceInventoryBuilder
from altamira_gen.packaging.manifest_builder import ManifestBuilder
from altamira_gen.packaging.result_models import (
    GenerationResult,
    PackageInfo,
    PackageMetricsSummary,
    ValidationSummary,
    WorkspaceInventory,
)
from altamira_gen.packaging.sha256 import calculate_sha256
from altamira_gen.registry.artifact_registry import ArtifactRegistry
from altamira_gen.validation.models import ValidationReport

_UNIT_RE = re.compile(r"[^A-Z0-9]+")


@dataclass
class PackageBuildResult:
    zip_path: Path
    zip_sha256: str
    zip_filename: str
    result_path: Path
    manifest_path: Path
    generation_result: GenerationResult


class PackageBuildError(Exception):
    """Error durante la construcción del paquete ZIP."""


class PackageBuilder:
    """Construye el paquete ZIP final de forma atómica.

    Flujo interno:
    1. Verificar can_package (no errores de validación pendientes).
    2. Construir inventario del workspace.
    3. Escribir manifest.xml (primera pasada, sin SHA-256).
    4. Escribir ZIP temporal; calcular SHA-256.
    5. Reescribir manifest.xml con SHA-256 y nombre final; reescribir ZIP.
    6. Renombrar temporal → nombre final (operación atómica en el SO).
    7. Guardar result.json en run_dir.

    La validación previa al empaquetado es obligatoria: un ZIP con errores de
    referencias, formato o secretos no debe llegar al consumidor.
    """

    def __init__(
        self,
        *,
        blueprint: PackageBlueprint,
        registry: ArtifactRegistry,
        workspace: Path,
        run_dir: Path,
        metrics: PackageMetrics,
        validation_report: ValidationReport,
        output_dir: Path,
        seed: int,
        fixed_timestamp: datetime | None = None,
    ) -> None:
        self._bp = blueprint
        self._registry = registry
        self._ws = workspace
        self._run_dir = run_dir
        self._metrics = metrics
        self._report = validation_report
        self._output_dir = output_dir
        self._seed = seed
        self._ts = fixed_timestamp or datetime.now(UTC)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self) -> PackageBuildResult:
        if self._report.has_errors:
            raise PackageBuildError(
                f"No se puede empaquetar: {self._report.error_count} errores de validación. "
                "Revisar validation-report.json."
            )

        pkg_dir = self._output_dir / "packages"
        pkg_dir.mkdir(parents=True, exist_ok=True)
        self._run_dir.mkdir(parents=True, exist_ok=True)

        inventory = WorkspaceInventoryBuilder(self._ws, self._registry).build()

        zip_filename = self._build_zip_filename()
        final_zip_path = pkg_dir / zip_filename
        temp_zip_path = pkg_dir / (zip_filename + ".tmp")

        # Primer pass: manifest sin SHA-256 (no conocemos el ZIP aún)
        manifest_path = self._ws / "manifest.xml"
        self._write_manifest(manifest_path, inventory, zip_filename="", zip_sha256="")

        try:
            # Escribir ZIP temporal
            self._write_zip(temp_zip_path)

            # SHA-256 del ZIP temporal
            sha256 = calculate_sha256(temp_zip_path)

            # Segundo pass: manifest con SHA-256 y nombre final
            self._write_manifest(
                manifest_path, inventory, zip_filename=zip_filename, zip_sha256=sha256
            )

            # Reescribir ZIP con manifest actualizado
            temp_zip_path.unlink()
            self._write_zip(temp_zip_path)
            sha256 = calculate_sha256(temp_zip_path)

            # Renombrar atomic
            os.replace(temp_zip_path, final_zip_path)

        except Exception:
            temp_zip_path.unlink(missing_ok=True)
            raise

        zip_size_bytes = final_zip_path.stat().st_size
        try:
            zip_path_str = str(final_zip_path.relative_to(Path.cwd()))
        except ValueError:
            zip_path_str = str(final_zip_path)

        # coincide=True solo cuando clasificación, rango de métricas y validación coinciden
        classification_matches = (
            self._bp.complexity == self._metrics.package_classification
            and self._metrics.all_in_range
            and not self._report.has_errors
        )

        # Guardar result.json
        generation_result = GenerationResult(
            run_id=self._bp.run_id,
            paquete=PackageInfo(
                nombre=zip_filename,
                ruta=zip_path_str,
                sha256=sha256,
                tamanio_bytes=zip_size_bytes,
            ),
            generated_at=self._ts,
            complexity=self._bp.complexity,
            unit_name=self._bp.unit_name,
            module_code=self._bp.module_code,
            seed=self._seed,
            metrics=PackageMetricsSummary(
                total_business_loc=self._metrics.total_business_loc,
                median_cyclomatic=self._metrics.median_cyclomatic,
                total_coupling=self._metrics.total_coupling,
                total_programs=self._metrics.total_programs,
                complexity_requested=self._bp.complexity,
                complexity_calculated=self._metrics.package_classification,
                classification_matches=classification_matches,
                all_in_range=self._metrics.all_in_range,
            ),
            inventory=inventory,
            validation=ValidationSummary(
                error_count=self._report.error_count,
                warning_count=self._report.warning_count,
                has_errors=self._report.has_errors,
                can_package=not self._report.has_errors,
                cycles_run=self._report.cycle,
            ),
        )
        result_path = self._run_dir / "result.json"
        result_path.write_text(generation_result.model_dump_json(indent=2), encoding="utf-8")

        return PackageBuildResult(
            zip_path=final_zip_path,
            zip_sha256=sha256,
            zip_filename=zip_filename,
            result_path=result_path,
            manifest_path=manifest_path,
            generation_result=generation_result,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_zip_filename(self) -> str:
        normalized = unicodedata.normalize("NFD", self._bp.unit_name)
        ascii_name = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
        unit = _UNIT_RE.sub("_", ascii_name.upper()).strip("_")
        ts = self._ts.strftime("%Y%m%d_%H%M%S")
        return f"PAQ_ICBC_AR_{unit}_{self._bp.complexity.value}_{ts}.zip"

    def _write_manifest(
        self,
        path: Path,
        inventory: WorkspaceInventory,
        zip_filename: str,
        zip_sha256: str,
    ) -> None:
        builder = ManifestBuilder(
            blueprint=self._bp,
            metrics=self._metrics,
            inventory=inventory,
            validation_report=self._report,
            seed=self._seed,
            zip_filename=zip_filename,
            zip_sha256=zip_sha256,
        )
        builder.write(path)

    def _write_zip(self, path: Path) -> None:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            manifest_path = self._ws / "manifest.xml"
            if manifest_path.is_file():
                zf.write(manifest_path, "manifest.xml")
            for layer in ["01-codigo", "02-parametria", "03-repositorio", "04-batch"]:
                layer_path = self._ws / layer
                if not layer_path.exists():
                    continue
                for file_path in sorted(layer_path.rglob("*")):
                    if file_path.is_file():
                        arc_name = file_path.relative_to(self._ws).as_posix()
                        zf.write(file_path, arc_name)
