"""Errores tipados del módulo de planning."""


class PlannerError(Exception):
    """Base para todos los errores del functional planner."""


class BlueprintValidationError(PlannerError):
    """El blueprint no supera la validación cruzada."""

    def __init__(self, message: str, issues: list[str]) -> None:
        super().__init__(message)
        self.issues = issues


class InventedIdError(PlannerError):
    """El LLM inventó un ID no presente en la lista preasignada."""

    def __init__(self, id_value: str, id_type: str) -> None:
        super().__init__(f"ID inventado: {id_value!r} (tipo: {id_type})")
        self.id_value = id_value
        self.id_type = id_type


class DuplicateIdError(PlannerError):
    """El LLM duplicó un ID en la respuesta."""

    def __init__(self, id_value: str) -> None:
        super().__init__(f"ID duplicado en respuesta LLM: {id_value!r}")
        self.id_value = id_value


class QuantityMismatchError(PlannerError):
    """El LLM devolvió una cantidad diferente a la preasignada."""

    def __init__(self, resource_type: str, expected: int, actual: int) -> None:
        super().__init__(
            f"Cantidad de {resource_type}: esperado {expected}, recibido {actual}"
        )
        self.resource_type = resource_type
        self.expected = expected
        self.actual = actual


class InvalidRegulationError(PlannerError):
    """El LLM usó una referencia regulatoria ausente del catálogo."""

    def __init__(self, regulation_id: str) -> None:
        super().__init__(f"Regulación no válida en catálogo: {regulation_id!r}")
        self.regulation_id = regulation_id


class VagueRuleError(PlannerError):
    """Una regla de negocio tiene descripción o condición demasiado vaga."""

    def __init__(self, rule_id: str, field: str, value: str) -> None:
        super().__init__(f"Regla {rule_id!r}: campo {field!r} demasiado vago: {value!r}")
        self.rule_id = rule_id
        self.field = field
        self.value = value


class BlueprintFileError(PlannerError):
    """No se puede cargar el blueprint desde un archivo."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"No se puede cargar blueprint de {path!r}: {reason}")
        self.path = path
        self.reason = reason


class PromptLoadError(PlannerError):
    """No se puede cargar o renderizar un prompt."""

    def __init__(self, prompt_name: str, reason: str) -> None:
        super().__init__(f"Error cargando prompt {prompt_name!r}: {reason}")
        self.prompt_name = prompt_name
        self.reason = reason


class RepairExhaustedError(PlannerError):
    """Se agotaron los ciclos de reparación semántica sin resolver los errores."""

    def __init__(self, last_issues: list[str]) -> None:
        super().__init__(f"Reparación agotada. Errores persistentes: {last_issues}")
        self.last_issues = last_issues
