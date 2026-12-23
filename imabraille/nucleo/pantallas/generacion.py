"""La parte del original que se ve en la pantalla: zoom, desplazamiento y punto actual."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.vectorial import Punto

from .origenes import Origen
from .perfiles import PerfilPantalla
from .zona import Mm, Unidad, Zona

ZOOM_MAX = 16.0


@dataclass(frozen=True)
class VistaPantalla:
    """Pines levantados y qué parte del original son, en su `unidad`."""

    malla: MallaPuntos
    zona: Zona
    unidad: Unidad
    zoom: float
    avisos: tuple[str, ...]
    _a_mm: Callable[[float, float], Mm] = field(repr=False, compare=False)

    def marca(self, x: float, y: float) -> frozenset[Punto]:
        """Cuadrado de 2 × 2 pines sobre un punto del original, o nada si no se ve.

        Va aparte de la malla para que el controlador pueda hacerlo parpadear.
        """
        z = self.zona
        holgura_x, holgura_y = 1e-9 * z.ancho, 1e-9 * z.alto
        if not (
            z.x_min - holgura_x <= x <= z.x_max + holgura_x
            and z.y_min - holgura_y <= y <= z.y_max + holgura_y
        ):
            return frozenset()
        columna, fila = (
            min(max(math.floor(mm / self.malla.pagina.distancia_mm + 1e-6), 0), pines - 2)
            for mm, pines in zip(self._a_mm(x, y), (self.malla.columnas, self.malla.filas)))
        return frozenset((fila + i, columna + j) for i in (0, 1) for j in (0, 1))


class Pantalla:
    """Un original en un dispositivo. Empieza entero, con zoom 1.

    El centro de la vista nunca sale del contenido. Al desplazarla, tampoco sus bordes, salvo lo
    que ya se vea fuera por haberla centrado en un punto cercano al límite.
    """

    def __init__(self, origen: Origen, perfil: PerfilPantalla) -> None:
        self.perfil = perfil
        self._origen, self._pagina = origen, perfil.pagina
        self._completa = origen.completa(self._pagina)
        self._contenido = origen.contenido(self._pagina)
        self.zoom, self.zona = 1.0, self._completa

    @property
    def unidad(self) -> Unidad:
        """En qué se mide la zona."""
        return self._origen.unidad

    def ampliar(self, zoom: float, centro: tuple[float, float] | None = None) -> None:
        """Cambia el zoom, entre 1 y `ZOOM_MAX`, y centra la vista en un punto del original.

        Sin `centro` se mantiene el que hay, y al reducir se vuelve hacia dentro del contenido.
        """
        zoom = min(max(zoom, 1.0), ZOOM_MAX)
        reduce, self.zoom = zoom < self.zoom, zoom
        c = self._contenido
        if zoom == 1:
            self.zona = self._completa
        elif centro is not None:
            self._centrar(
                min(max(centro[0], c.x_min), c.x_max), min(max(centro[1], c.y_min), c.y_max))
        else:
            x, y = self.zona.centro
            self._centrar(*(self._acotar(x, y) if reduce else (x, y)))

    def desplazar(self, derecha: float, abajo: float) -> bool:
        """Mueve la vista esas veces su ancho y su alto. False si ya estaba en el límite."""
        antes = self.zona
        x, y = antes.centro
        hacia_abajo = -1 if self._origen.unidad is Unidad.USUARIO else 1
        self._centrar(*self._acotar(
            x + derecha * antes.ancho, y + hacia_abajo * abajo * antes.alto, desde=(x, y)))
        ahora = self.zona.centro
        return math.dist(ahora, (x, y)) > 1e-9 * max(antes.ancho, antes.alto)

    def generar(self) -> VistaPantalla:
        """Dibuja lo que se ve. Lanza los errores del origen."""
        dibujo = self._origen.dibujar(self.zona, self._pagina)
        return VistaPantalla(
            dibujo.malla, self.zona, self._origen.unidad, self.zoom,
            (*self.perfil.avisos, *dibujo.avisos), dibujo.a_mm)

    def _centrar(self, x: float, y: float) -> None:
        self.zona = Zona.con_centro(
            x, y, self._completa.ancho / self.zoom, self._completa.alto / self.zoom)

    def _acotar(
        self, x: float, y: float, desde: tuple[float, float] | None = None
    ) -> tuple[float, float]:
        """El centro más cercano que no saca la vista del contenido, o no más que `desde`."""
        c, medio = self._contenido, 0.5 / self.zoom
        lugar = desde or (None, None)
        return (
            _acotar(x, lugar[0], medio * self._completa.ancho, c.x_min, c.x_max),
            _acotar(y, lugar[1], medio * self._completa.alto, c.y_min, c.y_max))


def _acotar(nuevo: float, actual: float | None, medio: float, menor: float, mayor: float) -> float:
    desde, hasta = menor + medio, mayor - medio
    if desde > hasta:  # cabe entero
        desde = hasta = (menor + mayor) / 2
    if actual is not None:
        desde, hasta = min(desde, actual), max(hasta, actual)
    return min(max(nuevo, desde), hasta)
