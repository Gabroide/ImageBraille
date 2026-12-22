"""Ampliar o reducir un dibujo respecto al tamaño con el que se ajusta a la página."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.pagina import Pagina

# Lo menos que merece la pena ampliar si no cabe todo lo que se pide.
AMPLIACION_MINIMA = 1.02


@dataclass(frozen=True)
class Ampliacion:
    """`factor` multiplica el tamaño ajustado y el píxel (x_px, y_px) queda en el centro."""

    factor: float
    x_px: float
    y_px: float

    def __post_init__(self) -> None:
        if self.factor <= 0:
            raise ValueError(M_("La ampliación debe ser mayor que cero."))

    def encajar(self, ajustado: Encaje, pagina: Pagina) -> Encaje:
        """Encaje ampliado a partir del que ajusta el dibujo a la página."""
        escala = ajustado.mm_por_px * self.factor
        ancho, alto = _extension(pagina)
        return Encaje(escala, ancho / 2 - self.x_px * escala, alto / 2 - self.y_px * escala)


def ampliar(
    actual: Ampliacion | None, factor: float, trazos: Sequence[np.ndarray], ajustado: Encaje,
    pagina: Pagina,
) -> Ampliacion | None:
    """Cambia el tamaño y centra los trazos, dados en píxeles, sin que lleguen al borde.

    Si no cabe todo lo que se pide, amplía lo que quepa. None si no se puede ampliar.
    """
    previo = 1.0 if actual is None else actual.factor
    if not trazos:
        return None
    puntos = np.concatenate([np.asarray(t, dtype=float).reshape(-1, 2) for t in trazos])
    minimo, maximo = puntos.min(axis=0), puntos.max(axis=0)
    margen = 2 * pagina.distancia_mm
    total = previo * factor
    for largo_px, disponible in zip(maximo - minimo, _extension(pagina)):
        if largo_px:
            total = min(total, (disponible - margen) / (largo_px * ajustado.mm_por_px))
    if total <= 0 or (factor > 1 and total < previo * AMPLIACION_MINIMA):
        return None
    x, y = (minimo + maximo) / 2
    return Ampliacion(float(total), float(x), float(y))


def _extension(pagina: Pagina) -> tuple[float, float]:
    """Ancho y alto de la malla, en mm."""
    return (
        (pagina.columnas - 1) * pagina.distancia_mm, (pagina.filas - 1) * pagina.distancia_mm)
