"""Clasificación de complejidad por LOC, ciclomática y regla del máximo."""

from altamira_gen.domain.models import ComplexityLevel

# Umbral inferior de business_loc para clasificar un programa en cada nivel.
# Los rangos se solapan; se aplica el mayor umbral superado.
_LOC_PROGRAM_THRESHOLDS: list[tuple[ComplexityLevel, int]] = [
    (ComplexityLevel.MUY_ALTA, 8000),
    (ComplexityLevel.ALTA, 4000),
    (ComplexityLevel.MEDIA, 2000),
]

# Bandas de business_loc TOTAL del paquete → clasificación y rango de score.
_LOC_PACKAGE_BANDS: list[tuple[ComplexityLevel, int, int, int]] = [
    (ComplexityLevel.BAJA,      14045,  1,  20),
    (ComplexityLevel.MEDIA,     54847, 21,  40),
    (ComplexityLevel.ALTA,     248547, 41,  60),
    (ComplexityLevel.MUY_ALTA, 600000, 61, 100),
]

# Bandas de mediana ciclomática del sistema → clasificación por dimensión ciclomática.
# Valores tomados de cyclomatic_system_max en complexity_profiles.yaml.
# BAJA: mediana ≤ 26; MEDIA: 27–32; ALTA: 33–41; MUY_ALTA: 42–78; >78 → MUY_ALTA.
_CYCLO_SYSTEM_BANDS: list[tuple[ComplexityLevel, int]] = [
    (ComplexityLevel.BAJA,      26),
    (ComplexityLevel.MEDIA,     32),
    (ComplexityLevel.ALTA,      41),
    (ComplexityLevel.MUY_ALTA,  78),
]

_LEVEL_ORDER: dict[ComplexityLevel, int] = {
    ComplexityLevel.BAJA: 0,
    ComplexityLevel.MEDIA: 1,
    ComplexityLevel.ALTA: 2,
    ComplexityLevel.MUY_ALTA: 3,
}
_LEVELS_ASCENDING: list[ComplexityLevel] = [
    ComplexityLevel.BAJA,
    ComplexityLevel.MEDIA,
    ComplexityLevel.ALTA,
    ComplexityLevel.MUY_ALTA,
]


def _max_level(a: ComplexityLevel, b: ComplexityLevel) -> ComplexityLevel:
    return a if _LEVEL_ORDER[a] >= _LEVEL_ORDER[b] else b


def classify_program_by_loc(business_loc: int) -> ComplexityLevel:
    """Clasifica un programa por business_loc (mayor umbral superado)."""
    for level, threshold in _LOC_PROGRAM_THRESHOLDS:
        if business_loc >= threshold:
            return level
    return ComplexityLevel.BAJA


def classify_by_cyclomatic(median_cyclomatic: int) -> ComplexityLevel:
    """Clasifica por mediana de ciclomática del sistema (regla de bandas ascendentes)."""
    for level, threshold in _CYCLO_SYSTEM_BANDS:
        if median_cyclomatic <= threshold:
            return level
    return ComplexityLevel.MUY_ALTA


def system_classification(program_levels: list[ComplexityLevel]) -> ComplexityLevel:
    """Regla del máximo sobre LOC: el nivel más alto presente determina la complejidad."""
    if not program_levels:
        return ComplexityLevel.BAJA
    max_idx = max(_LEVEL_ORDER[lvl] for lvl in program_levels)
    return _LEVELS_ASCENDING[max_idx]


def classify_system_multidim(
    program_levels: list[ComplexityLevel],
    median_cyclomatic: int,
) -> ComplexityLevel:
    """Regla del máximo sobre LOC y ciclomática (dos dimensiones)."""
    loc_level = system_classification(program_levels)
    cyc_level = classify_by_cyclomatic(median_cyclomatic)
    return _max_level(loc_level, cyc_level)


def classify_and_score(total_business_loc: int) -> tuple[ComplexityLevel, float]:
    """Clasifica el paquete y calcula su score por interpolación lineal en la banda LOC.

    Retorna (ComplexityLevel, score) donde score está en el rango de la banda.
    """
    prev_max = 0
    for level, threshold, score_min, score_max in _LOC_PACKAGE_BANDS:
        if total_business_loc <= threshold:
            loc_range = max(threshold - prev_max, 1)
            fraction = (total_business_loc - prev_max) / loc_range
            score = score_min + fraction * (score_max - score_min)
            return level, round(score, 1)
        prev_max = threshold
    return ComplexityLevel.MUY_ALTA, 100.0


def classify_package_multidim(
    total_business_loc: int,
    median_cyclomatic: int,
) -> tuple[ComplexityLevel, float]:
    """Clasifica el paquete aplicando regla del máximo sobre LOC y ciclomática.

    El score se calcula siempre en base a LOC para mantener interpretabilidad.
    El nivel final es el máximo entre la clasificación por LOC y la ciclomática.
    """
    loc_level, score = classify_and_score(total_business_loc)
    cyc_level = classify_by_cyclomatic(median_cyclomatic)
    final_level = _max_level(loc_level, cyc_level)
    return final_level, score
