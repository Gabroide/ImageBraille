"""Parte del original que se ve en una pantalla y su dibujo."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto

from imabraille.nucleo.malla import MallaPuntos

Mm = tuple[float, float]


class Unidad(Enum):
    """En qué se mide la parte que se ve."""

    USUARIO = auto()  # las de los ejes de la gráfica, con y hacia arriba
    MM = auto()  # desde el primer punto de la página, con y hacia abajo


@dataclass(frozen=True)
class Zona:
    """Rectángulo del original."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float

    @property
    def ancho(self) -> float:
        return self.x_max - self.x_min

    @property
    def alto(self) -> float:
        return self.y_max - self.y_min

    @property
    def centro(self) -> tuple[float, float]:
        return (self.x_min + self.x_max) / 2, (self.y_min + self.y_max) / 2

    @classmethod
    def con_centro(cls, x: float, y: float, ancho: float, alto: float) -> "Zona":
        return cls(x - ancho / 2, x + ancho / 2, y - alto / 2, y + alto / 2)


@dataclass(frozen=True)
class DibujoPantalla:
    """Malla de la pantalla, paso de un punto del original a sus mm, y avisos."""

    malla: MallaPuntos
    a_mm: Callable[[float, float], Mm]
    avisos: tuple[str, ...]
