"""Lo que se obtiene de un dibujo vectorial, sea cual sea su formato."""

from dataclasses import dataclass, field

import numpy as np

from imabraille.nucleo.imagen import Encaje, encajar
from imabraille.nucleo.linea import Linea
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import EleccionRegion
from imabraille.nucleo.rotulos.modelo import Rotulo

EXTENSIONES_VECTORIALES = (".svg",)


class ErrorImportacion(ValueError):
    """El dibujo no se puede importar; el mensaje es para el usuario."""


@dataclass(frozen=True, eq=False)
class ImagenIncrustada:
    """Imagen BGR que ocupa el rectángulo que empieza en (x, y), en píxeles del dibujo."""

    identificador: str
    imagen: np.ndarray
    x: int
    y: int
    capa: str = ""


@dataclass(frozen=True, eq=False)
class Importacion:
    """Contenido de un dibujo, en píxeles de `imagen`, que es su vista previa en BGR.

    `regiones` son propuestas: no se usan hasta que el usuario las acepta. `nombres` da el de las
    líneas que lo tienen. `mm_por_px` es la escala a tamaño real, o None si no se conoce.
    """

    imagen: np.ndarray
    lineas: tuple[Linea, ...]
    rotulos: tuple[Rotulo, ...] = ()
    regiones: tuple[EleccionRegion, ...] = ()
    incrustadas: tuple[ImagenIncrustada, ...] = ()
    avisos: tuple[str, ...] = ()
    nombres: dict[str, str] = field(default_factory=dict)
    mm_por_px: float | None = None

    @property
    def tamano_mm(self) -> tuple[float, float] | None:
        """Ancho y alto a tamaño real, o None si no se conoce."""
        if self.mm_por_px is None:
            return None
        alto, ancho = self.imagen.shape[:2]
        return (ancho - 1) * self.mm_por_px, (alto - 1) * self.mm_por_px

    def cabe(self, pagina: Pagina) -> bool:
        """Si a tamaño real cabe en la malla de la página."""
        if self.tamano_mm is None:
            return False
        ancho, alto = self.tamano_mm
        return (ancho <= (pagina.columnas - 1) * pagina.distancia_mm
                and alto <= (pagina.filas - 1) * pagina.distancia_mm)

    def encajar(self, pagina: Pagina, tamano_real: bool = False) -> Encaje:
        """Centrado en la página, a tamaño real si se pide o, si no, lo más grande posible."""
        alto, ancho = self.imagen.shape[:2]
        if not tamano_real or self.mm_por_px is None:
            return encajar(ancho, alto, pagina)
        escala = self.mm_por_px
        return Encaje(
            escala,
            ((pagina.columnas - 1) * pagina.distancia_mm - (ancho - 1) * escala) / 2,
            ((pagina.filas - 1) * pagina.distancia_mm - (alto - 1) * escala) / 2)
