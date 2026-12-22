"""Puntos de las parábolas y las hipérbolas, desde su centro o su vértice."""

import math

import numpy as np

from .elementos import Conica, TipoConica

MUESTRAS = 1501  # impar: una es el vértice
_CERCA = 2.0  # parámetro hasta donde debe verse la curva si la figura se ajusta a la página


def extension_conica(conica: Conica) -> np.ndarray:
    """La parte más cercana al centro, que debe caber en la página."""
    return np.vstack([_rama(conica, _CERCA, lado) for lado in _lados(conica)])


def ramas(conica: Conica, lejos: float) -> list[np.ndarray]:
    """Una por rama, hasta más allá de la distancia `lejos`, en unidades del plano."""
    a, b = float(conica.semieje_a), float(conica.semieje_b)
    if conica.tipo is TipoConica.PARABOLA:
        hasta = min(lejos / (2 * a), math.sqrt(lejos / a))
    else:
        hasta = min(math.acosh(max(lejos / a, 1.0)), math.asinh(lejos / b))
    return [_rama(conica, max(hasta, 1e-3), lado) for lado in _lados(conica)]


def _lados(conica: Conica) -> tuple[int, ...]:
    return (1,) if conica.tipo is TipoConica.PARABOLA else (1, -1)


def _rama(conica: Conica, hasta: float, lado: int) -> np.ndarray:
    a, b = float(conica.semieje_a), float(conica.semieje_b)
    t = np.linspace(-hasta, hasta, MUESTRAS)
    if conica.tipo is TipoConica.PARABOLA:
        x, y = a * t**2, 2 * a * t
    else:
        x, y = lado * a * np.cosh(t), b * np.sinh(t)
    giro = math.radians(float(conica.giro))
    return np.column_stack([
        x * math.cos(giro) - y * math.sin(giro), x * math.sin(giro) + y * math.cos(giro)])
