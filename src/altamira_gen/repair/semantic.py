"""Reparación semántica por LLM para issues que no pueden resolverse por reglas."""

import logging
from typing import TYPE_CHECKING

from pydantic import BaseModel

from altamira_gen.validation.models import RepairAction, ValidationReport

if TYPE_CHECKING:
    from altamira_gen.llm.protocol import LLMProvider

log = logging.getLogger(__name__)

_SEMANTIC_CODES = frozenset({"TRACE-002", "COBOL-002"})


class SemanticRepairResponse(BaseModel):
    """Respuesta del LLM para una reparación semántica."""

    issue_code: str
    file: str | None = None
    description: str
    patch_applied: bool = False


def plan_semantic_repairs(report: ValidationReport) -> list[RepairAction]:
    """Produce la lista de RepairActions para issues que requieren LLM."""
    seen: set[tuple[str, str | None]] = set()
    actions: list[RepairAction] = []

    for issue in report.errors():
        if issue.code not in _SEMANTIC_CODES:
            continue
        key = (issue.code, issue.file)
        if key in seen:
            continue
        seen.add(key)
        actions.append(
            RepairAction(
                issue_code=issue.code,
                artifact_id=issue.artifact_id,
                file=issue.file,
                description=issue.message,
                is_semantic=True,
            )
        )

    return actions


def apply_semantic_repairs(
    actions: list[RepairAction],
    llm: "LLMProvider",
) -> list[str]:
    """Invoca al LLM para cada acción semántica y retorna archivos modificados.

    En la práctica, las reparaciones semánticas complejas requieren integración
    con el renderer. Esta implementación registra cada intento sin aplicar
    cambios automáticos al código generado, ya que modificar COBOL estructural
    sin el contexto completo del SemanticModel puede introducir inconsistencias.
    """
    modified: list[str] = []

    for action in actions:
        try:
            response = llm.generate_json(
                system_prompt=_SYSTEM_PROMPT,
                user_prompt=_user_prompt(action),
                response_model=SemanticRepairResponse,
                temperature=0.0,
            )
            assert isinstance(response, SemanticRepairResponse)
            log.info(
                "Reparación semántica [%s]: %s",
                action.issue_code,
                response.description,
            )
        except Exception as exc:
            log.warning("Fallo reparación semántica [%s]: %s", action.issue_code, exc)

    return modified


_SYSTEM_PROMPT = """Eres un asistente especializado en COBOL IBM z/OS.
Tu rol es analizar issues de validación de programas COBOL sintéticos y proponer
una descripción de la reparación necesaria.
No inventes nombres de programas, tablas o copybooks fuera del registro proporcionado.
Responde en JSON siguiendo el schema proporcionado."""


def _user_prompt(action: RepairAction) -> str:
    return (
        f"Issue de validación: código={action.issue_code}, "
        f"archivo={action.file!r}, descripción={action.description!r}. "
        "Propón una descripción breve de la corrección necesaria. "
        "No generes código COBOL completo. "
        "Devuelve JSON con: issue_code, file, description, patch_applied=false."
    )
