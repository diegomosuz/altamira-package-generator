"""ValidationSuite: orquestador de los 14 validadores del paquete Altamira.

Los validadores producen dos tipos de flag al ejecutar ``altamira-gen validate <zip>``:

- ``STRUCTURAL_VALID``: el ZIP tiene estructura correcta, ``manifest.xml`` presente y
  XML bien formado, y no hay path traversal. No requiere leer el perfil de complejidad.

- ``PROFILE_VALID``: las métricas del manifest (LOC, programas, copybooks, tablas,
  clasificación ciclomática) caen dentro de los rangos de ``complexity_profiles.yaml``
  para el perfil declarado. Solo se evalúa si ``STRUCTURAL_VALID=true``.

Si algún validador devuelve errores de severidad ERROR, el empaquetado se bloquea:
``PackageBuilder.build()`` lanza ``PackageBuildError`` antes de escribir el ZIP.
Esto garantiza que ningún ZIP con referencias rotas, secretos o formato inválido llega
al directorio de salida.
"""

import json
import logging
from pathlib import Path

from altamira_gen.validation.cobol_format import CobolFormatValidator
from altamira_gen.validation.cobol_refs import CallReferenceValidator, CopyReferenceValidator
from altamira_gen.validation.controlm_validator import ControlMValidator
from altamira_gen.validation.jcl_validator import JclProcValidator
from altamira_gen.validation.metrics_validator import MetricsValidator
from altamira_gen.validation.models import ValidationContext, ValidationIssue, ValidationReport
from altamira_gen.validation.naming import NamingValidator
from altamira_gen.validation.protocol import PackageValidator
from altamira_gen.validation.repository import AltamiraRepositoryValidator
from altamira_gen.validation.secret_validator import SecretAndSyntheticDataValidator
from altamira_gen.validation.snapshot_validator import SnapshotMetadataValidator
from altamira_gen.validation.sql_validator import DdlSnapshotValidator, SqlValidator
from altamira_gen.validation.structure import StructureValidator
from altamira_gen.validation.traceability import BusinessRuleTraceabilityValidator
from altamira_gen.validation.xml_validator import XmlValidator

log = logging.getLogger(__name__)

_DEFAULT_VALIDATORS: list[PackageValidator] = [
    StructureValidator(),
    NamingValidator(),
    CobolFormatValidator(),
    CopyReferenceValidator(),
    CallReferenceValidator(),
    SqlValidator(),
    DdlSnapshotValidator(),
    JclProcValidator(),
    ControlMValidator(),
    XmlValidator(),
    AltamiraRepositoryValidator(),
    BusinessRuleTraceabilityValidator(),
    SnapshotMetadataValidator(),
    MetricsValidator(),
    SecretAndSyntheticDataValidator(),
]


class ValidationSuite:
    """Ejecuta todos los validadores y produce un ``ValidationReport``.

    Los validadores son independientes entre sí: un fallo en uno no impide la ejecución
    de los demás. Si un validador lanza una excepción inesperada, se registra como
    ``SUITE-999`` y el resto continúa, para maximizar la información de diagnóstico.
    """

    def __init__(self, validators: list[PackageValidator] | None = None) -> None:
        self._validators = validators if validators is not None else _DEFAULT_VALIDATORS

    def run(self, ctx: ValidationContext, cycle: int = 0) -> ValidationReport:
        """Ejecuta todos los validadores y retorna el reporte consolidado."""
        all_issues: list[ValidationIssue] = []

        for validator in self._validators:
            validator_name = type(validator).__name__
            try:
                issues = validator.validate(ctx)
                all_issues.extend(issues)
                log.debug(
                    "%s: %d issue(s)", validator_name, len(issues)
                )
            except Exception as exc:
                log.error("Error en %s: %s", validator_name, exc, exc_info=True)
                # Continuar con el resto de validadores
                all_issues.append(
                    ValidationIssue(
                        code="SUITE-999",
                        severity=__import__(
                            "altamira_gen.validation.models",
                            fromlist=["ValidationSeverity"],
                        ).ValidationSeverity.ERROR,
                        category=__import__(
                            "altamira_gen.validation.models",
                            fromlist=["ValidationCategory"],
                        ).ValidationCategory.STRUCTURE,
                        message=f"Error interno en {validator_name}: {exc}",
                        suggestion="Reportar el error al equipo de desarrollo",
                    )
                )

        report = ValidationReport.from_issues(
            run_id=ctx.run_id,
            workspace=str(ctx.workspace),
            issues=all_issues,
            cycle=cycle,
        )

        log.info(
            "Validación ciclo %d: %d errores, %d warnings",
            cycle,
            report.error_count,
            report.warning_count,
        )

        return report

    def save_report(self, report: ValidationReport, path: Path) -> None:
        """Guarda el ValidationReport en un archivo JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            report.model_dump_json(indent=2),
            encoding="utf-8",
        )
        log.debug("Reporte guardado: %s", path)

    def load_report(self, path: Path) -> ValidationReport:
        """Carga un ValidationReport desde un archivo JSON."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return ValidationReport.model_validate(data)
