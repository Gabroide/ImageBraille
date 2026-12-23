"""Lo que se dibuja en una figura."""

import math
from dataclasses import dataclass

from imabraille.i18n import M_
from imabraille.nucleo.funciones.ventana import Ventana

from .elementos import Elemento
from .exactos import ErrorGeometria


@dataclass(frozen=True)
class Figura:
    """Elementos en un plano. Sin `mm_por_unidad` ni `ventana`, la figura se ajusta a la página.

    `ventana` es la parte del plano que se dibuja; lo que sale de ella se recorta.
    `ocultos` no se dibujan, pero cuentan para la escala: es la misma con ellos y sin ellos.
    """

    elementos: tuple[Elemento, ...]
    ejes: bool = False
    mm_por_unidad: float | None = None
    ventana: Ventana | None = None
    ocultos: tuple[Elemento, ...] = ()

    def __post_init__(self) -> None:
        if not self.elementos + self.ocultos:
            raise ErrorGeometria(M_("La figura no tiene ningún elemento"))
        mm = self.mm_por_unidad
        if mm is not None and not (math.isfinite(mm) and mm > 0):
            raise ErrorGeometria(M_("La escala debe ser mayor que 0 mm por unidad"))
