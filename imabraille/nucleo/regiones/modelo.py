"""Región cerrada de un gráfico, su trama y lo que el usuario ha elegido para ella."""

from dataclasses import dataclass
from enum import Enum

from imabraille.i18n import N_

# Vértices (x, y).
Poligono = tuple[tuple[float, float], ...]


class Trama(Enum):
    """Catálogo de texturas, con su nombre para el usuario."""

    DISPERSO = N_("punteado disperso")
    DENSO = N_("punteado denso")
    HORIZONTAL = N_("rayado horizontal")
    VERTICAL = N_("rayado vertical")
    DIAGONAL = N_("rayado diagonal")
    CUADRICULA = N_("cuadrícula")


class OrigenRegion(Enum):
    """De dónde sale: de las líneas de una imagen o de una gráfica calculada."""

    IMAGEN = "imagen"
    GRAFICA = "gráfica"


@dataclass(frozen=True)
class Region:
    """Polígonos en mm de la malla. Sin nombre o sin trama si no los tiene."""

    identificador: str
    exterior: Poligono
    huecos: tuple[Poligono, ...] = ()
    nombre: str = ""
    trama: Trama | None = None
    origen: OrigenRegion = OrigenRegion.IMAGEN

    @property
    def area_cm2(self) -> float:
        """Superficie sin los huecos."""
        return (_area(self.exterior) - sum(map(_area, self.huecos))) / 100

    @property
    def centro(self) -> tuple[float, float]:
        """Centro, en mm, del rectángulo que la contiene."""
        xs, ys = zip(*self.exterior)
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


@dataclass(frozen=True)
class EleccionRegion:
    """Nombre y trama que el usuario ha dado a una región.

    El punto interior y el área, en píxeles de la imagen, sirven para reconocerla cuando su
    contorno cambia un poco al cambiar los filtros. Sin nombre se usa el automático.
    """

    identificador: str
    x: float
    y: float
    area: float
    nombre: str = ""
    trama: Trama | None = None


def _area(poligono: Poligono) -> float:
    siguientes = poligono[1:] + poligono[:1]
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poligono, siguientes))) / 2
