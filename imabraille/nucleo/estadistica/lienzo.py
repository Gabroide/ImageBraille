"""Malla de un gráfico estadístico: ejes numéricos, líneas, rellenos y claves."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM, ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.funciones.ejes import CADA_LARGA, EJE_X, EJE_Y
from imabraille.nucleo.funciones.simbolos import Posicion, apuntar_eje, poner_eje
from imabraille.nucleo.funciones.ventana import MARGEN, hasta_marca, marcas
from imabraille.nucleo.legibilidad.origen import Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Region
from imabraille.nucleo.regiones.tramas import Texturas, crear_texturas
from imabraille.nucleo.rotulos.claves import LETRAS, clave

MAX_MARCAS = 15
# Desde el eje hasta lo primero que se dibuja: la marca larga y 2 puntos vacíos.
INICIO = 5
# Entre el dibujo y las claves de las categorías, en el borde de la hoja.
HUECO_CLAVES = 2
# Malla más pequeña, en puntos, en la que cabe un gráfico.
LADO_MIN = 40


class NoDibujable(Exception):
    """El gráfico no se puede dibujar con esos datos en esa página. El texto es el aviso."""


@dataclass(frozen=True)
class EjeNumerico:
    """Eje con marcas. `desde` y `hasta` son la fila o la columna de sus valores extremos."""

    nombre: str
    minimo: float
    maximo: float
    paso: float
    desde: int
    hasta: int

    @property
    def cruce(self) -> float:
        """Valor en el que lo corta el otro eje: 0 o, si no está, el extremo más cercano."""
        return min(max(0.0, self.minimo), self.maximo)

    def lugar(self, valor: float) -> int:
        """Fila o columna más cercana a un valor."""
        parte = (valor - self.minimo) / (self.maximo - self.minimo)
        return math.floor(self.desde + parte * (self.hasta - self.desde) + 0.5 + 1e-9)

    def mm_entre_marcas(self, distancia_mm: float) -> float:
        """Distancia en el papel entre dos marcas seguidas."""
        puntos = abs(self.hasta - self.desde) * self.paso / (self.maximo - self.minimo)
        return puntos * distancia_mm


def eje_numerico(
    nombre: str, minimo: float, maximo: float, desde: int, hasta: int, enteros: bool = False
) -> EjeNumerico:
    """Eje que acaba en una marca por cada lado. Con `enteros`, las marcas también lo son."""
    if minimo == maximo:
        holgura = max(1.0, abs(minimo) * 0.1)
        minimo, maximo = minimo - (holgura if minimo else 0), maximo + holgura
    minimo, maximo, paso = hasta_marca(minimo, maximo, abs(hasta - desde), MAX_MARCAS)
    if enteros and paso < 1:
        minimo, maximo, paso = math.floor(minimo), math.ceil(maximo), 1.0
    return EjeNumerico(nombre, minimo, maximo, paso, desde, hasta)


def con_holgura(valores: Sequence[float]) -> tuple[float, float]:
    """Rango algo mayor que el de los valores, sin pasar al otro lado del 0."""
    menor, mayor = min(valores), max(valores)
    holgura = 0.05 * (mayor - menor)
    return (
        max(menor - holgura, 0.0) if menor >= 0 else menor - holgura,
        min(mayor + holgura, 0.0) if mayor <= 0 else mayor + holgura)


class Lienzo:
    """Lo dibujado hasta ahora. Las posiciones son (fila, columna)."""

    def __init__(self, pagina: Pagina) -> None:
        self.pagina = pagina
        self.malla = MallaPuntos(pagina)
        if min(self.malla.filas, self.malla.columnas) < LADO_MIN:
            raise NoDibujable(M_("La página es demasiado pequeña para un gráfico."))
        self.con_letras = pagina.distancia_mm == DISTANCIA_LETRAS_MM
        self.polilineas: list[np.ndarray] = []
        self.regiones: list[Region] = []
        self.simbolos: list[Posicion] = []
        self.claves: list[ClaveGrafica] = []
        self.ejes: list[EjeNumerico] = []
        self.avisos: list[str] = []
        self.registro = Registro()
        self._lineas = 0
        self._zonas = np.zeros((self.malla.filas, self.malla.columnas), dtype=bool)

    @property
    def abajo(self) -> int:
        """Última fila del dibujo si las claves de las categorías van debajo."""
        return self.malla.filas - 1 - MARGEN - HUECO_CLAVES

    def a_mm(self, puntos: Iterable[Posicion]) -> np.ndarray:
        """Puntos de la malla en mm (x, y), uno por fila."""
        return np.array([self.malla.punto_a_mm(*p) for p in puntos])

    def poner(self, puntos: Iterable[Posicion]) -> None:
        """Activa los puntos."""
        for punto in puntos:
            self.malla.poner(*punto)

    def apuntar_linea(self, camino: Iterable[Posicion]) -> None:
        """Dice por dónde pasa la siguiente línea; se numeran en el orden en que se dibujan."""
        self._lineas += 1
        self.registro.linea(
            f"linea-{self._lineas}", M_("la línea {numero}", numero=self._lineas), camino)

    def linea_quebrada(self, vertices: Sequence[Posicion]) -> None:
        """Une los vértices con segmentos, que conservan las esquinas."""
        self.polilineas.append(self.a_mm(vertices))
        camino = [p for par in zip(vertices, vertices[1:]) for p in segmento(*par)]
        self.poner(camino)
        self.apuntar_linea(camino)
        self.registro.vectores.trazo(self.polilineas[-1], camino)

    def eje(
        self, horizontal: bool, posicion: int, origen: int, punta: int,
        marcas_eje: Iterable[tuple[int, bool]] = (),
    ) -> list[Posicion]:
        """Dibuja un eje, como `poner_eje`."""
        marcas_eje = list(marcas_eje)
        linea = poner_eje(self.malla, horizontal, posicion, origen, punta, marcas_eje)
        apuntar_eje(
            self.registro.vectores, self.malla, horizontal, posicion, origen, punta, marcas_eje)
        self.registro.ejes({EJE_X if horizontal else EJE_Y: linea})
        return linea

    def eje_de_valores(self, eje: EjeNumerico, posicion: int, cruce: int) -> list[Posicion]:
        """Dibuja el eje en la fila o columna `posicion`, sin marca en `cruce`."""
        horizontal = eje.hasta > eje.desde
        donde = [
            (eje.lugar(k * eje.paso), k % CADA_LARGA == 0)
            for k in marcas(eje.minimo, eje.maximo, eje.paso)]
        self.ejes.append(eje)
        return self.eje(
            horizontal, posicion, eje.desde,
            self.malla.columnas - 1 if horizontal else 0, [m for m in donde if m[0] != cruce])

    def ancho_clave(self, cantidad: int) -> int:
        """Columnas de la clave más larga si hay tantas."""
        if not self.con_letras:
            return 3
        return 2 if cantidad <= len(LETRAS) else 5

    def poner_claves(self, lugares: Sequence[Posicion]) -> None:
        """Añade una clave centrada en cada lugar; siguen a las que ya hay."""
        ya = len(self.claves)
        nuevas = [ClaveGrafica(clave(ya + i), *lugar) for i, lugar in enumerate(lugares)]
        try:
            dibujadas = dibujar_claves(self.malla, nuevas)
        except ErrorTraduccion as error:
            self.avisos.append(M_("No se han dibujado las claves. {error}", error=error))
            return
        self.claves += nuevas
        self.malla = dibujadas.malla
        self._zonas |= dibujadas.zonas
        self.avisos += dibujadas.avisos
        self.registro.claves(dibujadas)

    def rellenar(self, regiones: Sequence[Region]) -> Texturas:
        """Dibuja las tramas, lejos de las líneas y las claves."""
        texturas = crear_texturas(regiones, self.malla, self._zonas)
        self.regiones += regiones
        self.poner(texturas.puntos)
        self.registro.tramas(texturas, self.malla)
        return texturas
