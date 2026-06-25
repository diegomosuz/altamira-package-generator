"""Agregación estadística de métricas por sistema y paquete."""

import statistics


def median_int_list(values: list[int]) -> float:
    """Mediana de una lista de enteros. Retorna 0.0 si la lista está vacía."""
    if not values:
        return 0.0
    return float(statistics.median(values))
