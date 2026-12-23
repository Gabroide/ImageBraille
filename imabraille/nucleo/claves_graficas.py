"""Claves dentro del gráfico: letras braille hechas con puntos de la malla.

Solo a 2,5 mm los puntos de la malla tienen la separación del braille de texto. Con las
otras distancias, cada clave se sustituye por un símbolo de referencia.
"""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.malla import MallaPuntos

DISTANCIA_LETRAS_MM = 2.5
# Las pantallas táctiles pueden tener una distancia algo distinta de la del papel.
TOLERANCIA_LETRAS_MM = 0.2
# Columnas entre el inicio de una celda y el de la siguiente (7,5 mm).
ENTRE_CELDAS = 3
# Puntos vacíos alrededor de la clave.
MARGEN = 1
# Puntos impresos de la línea guía, alternados con huecos.
PUNTOS_GUIA = 6
# La guía puede acabar a esta distancia de la referencia si hay algo dibujado sobre ella.
CERCA = 2
# Más lejos, ninguna guía alcanza la referencia.
RADIO_BUSQUEDA = 2 * PUNTOS_GUIA + CERCA + MARGEN + ENTRE_CELDAS
ROMBO = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], dtype=bool)

Punto = tuple[int, int]


@dataclass(frozen=True)
class ClaveGrafica:
    """Letras de la clave y punto de la malla al que se refiere."""

    texto: str
    fila: int
    columna: int


@dataclass(frozen=True)
class ClavesDibujadas:
    """Malla nueva con las claves y una frase por cada clave que no cabe.

    `zonas` marca las celdas enteras de las claves, también donde no tienen punto. `lugares` son
    las claves pedidas con sus puntos y los de su guía, o sin ninguno si no caben.
    """

    malla: MallaPuntos
    avisos: tuple[str, ...]
    zonas: np.ndarray
    lugares: tuple[tuple[ClaveGrafica, frozenset[Punto]], ...] = field(default=(), repr=False)

    @property
    def puntos(self) -> tuple[frozenset[Punto], ...]:
        """Los de cada clave dibujada."""
        return tuple(puntos for _, puntos in self.lugares if puntos)


@dataclass(frozen=True)
class Colocado:
    """Sitio de un dibujo: su esquina superior izquierda y los puntos de su guía, si la lleva."""

    esquina: Punto
    guia: tuple[Punto, ...] = ()


def dibujar_claves(
    malla: MallaPuntos, claves: Iterable[ClaveGrafica], tabla: Tabla = Tabla.ESPANOL
) -> ClavesDibujadas:
    """Pone cada clave centrada en su punto o en el hueco libre más cercano, con una guía.

    Lanza `ErrorTraduccion` si no se pueden pasar las letras a braille.
    """
    puntos = malla.matriz.copy()
    zonas = np.zeros_like(puntos)
    con_letras = abs(malla.pagina.distancia_mm - DISTANCIA_LETRAS_MM) <= TOLERANCIA_LETRAS_MM
    claves = list(claves)
    dibujos = [letras(clave.texto, tabla) if con_letras else ROMBO for clave in claves]
    sitios = colocar_dibujos(
        puntos, [(dibujo, (c.fila, c.columna)) for dibujo, c in zip(dibujos, claves)])
    avisos, lugares = [], []
    for clave, dibujo, sitio in zip(claves, dibujos, sitios):
        if sitio is not None:
            fila, columna = sitio.esquina
            zonas[fila:fila + dibujo.shape[0], columna:columna + dibujo.shape[1]] = True
            suyos = {(fila + f, columna + c) for f, c in np.argwhere(dibujo).tolist()}
            lugares.append((clave, frozenset(suyos.union(sitio.guia))))
            continue
        lugares.append((clave, frozenset()))
        lugar = {"clave": clave.texto, "fila": clave.fila + 1, "columna": clave.columna + 1}
        avisos.append(
            M_("La clave «{clave}» no cabe cerca de la fila {fila}, columna {columna}, "
               "y no está en el dibujo.", **lugar) if con_letras else
            M_("El símbolo de la clave «{clave}» no cabe cerca de la fila {fila}, "
               "columna {columna}, y no está en el dibujo.", **lugar))
    nueva = MallaPuntos(malla.pagina)
    for fila, columna in np.argwhere(puntos):
        nueva.poner(int(fila), int(columna))
    return ClavesDibujadas(nueva, tuple(avisos), zonas, tuple(lugares))


def colocar_dibujos(
    puntos: np.ndarray, pedidos: Sequence[tuple[np.ndarray, Punto]]
) -> list[Colocado | None]:
    """Añade a `puntos` cada dibujo, centrado en su punto o en el hueco más cercano con una guía.

    Los que caben en su sitio se colocan antes, para que otro desplazado no se lo quite. None si
    no hay hueco.
    """
    sitios: list[Colocado | None] = []
    for dibujo, lugar in pedidos:
        esquina = _esquina(dibujo, *lugar)
        libre = _libre(puntos, dibujo, esquina)
        if libre:
            _estampar(puntos, dibujo, esquina)
        sitios.append(Colocado(esquina) if libre else None)
    return [
        sitio or _colocar_cerca(puntos, dibujo, lugar)
        for sitio, (dibujo, lugar) in zip(sitios, pedidos)]


def letras(texto: str, tabla: Tabla) -> np.ndarray:
    """Celdas de 3 × 2 puntos: 1-2-3 en la columna izquierda y 4-5-6 en la derecha."""
    mascaras = Traductor().a_braille(texto, tabla)
    dibujo = np.zeros((3, ENTRE_CELDAS * len(mascaras) - 1), dtype=bool)
    for numero, mascara in enumerate(mascaras):
        for punto in range(6):
            if mascara >> punto & 1:
                dibujo[punto % 3, ENTRE_CELDAS * numero + punto // 3] = True
    return dibujo


def _esquina(dibujo: np.ndarray, fila: int, columna: int) -> Punto:
    """Esquina superior izquierda del dibujo centrado en el punto."""
    alto, ancho = dibujo.shape
    return fila - (alto - 1) // 2, columna - (ancho - 1) // 2


def _libre(puntos: np.ndarray, dibujo: np.ndarray, esquina: Punto) -> bool:
    """Si el dibujo cabe en la malla y no hay puntos en él ni en su margen."""
    (fila, columna), (alto, ancho) = esquina, dibujo.shape
    if fila < 0 or columna < 0 or fila + alto > puntos.shape[0] or columna + ancho > puntos.shape[1]:
        return False
    return not puntos[
        max(fila - MARGEN, 0):fila + alto + MARGEN,
        max(columna - MARGEN, 0):columna + ancho + MARGEN].any()


def _estampar(puntos: np.ndarray, dibujo: np.ndarray, esquina: Punto) -> None:
    fila, columna = esquina
    puntos[fila:fila + dibujo.shape[0], columna:columna + dibujo.shape[1]] |= dibujo


def _colocar_cerca(
    puntos: np.ndarray, dibujo: np.ndarray, referencia: Punto
) -> Colocado | None:
    """Pone el dibujo en el hueco más cercano al que llega una guía. None si no hay."""
    ocupados = cv2.dilate(puntos.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    for centro in _espiral(referencia):
        esquina = _esquina(dibujo, *centro)
        if not _libre(puntos, dibujo, esquina):
            continue
        guia = _guia(puntos, ocupados, dibujo, esquina, centro, referencia)
        if guia is not None:
            _estampar(puntos, dibujo, esquina)
            for punto in guia:
                puntos[punto] = True
            return Colocado(esquina, tuple(guia))
    return None


def _espiral(centro: Punto) -> Iterator[Punto]:
    """Puntos alrededor del centro, del más cercano al más lejano."""
    lado = range(-RADIO_BUSQUEDA, RADIO_BUSQUEDA + 1)
    pasos = sorted(((f, c) for f in lado for c in lado), key=lambda p: (p[0] ** 2 + p[1] ** 2, p))
    for fila, columna in pasos[1:]:
        yield centro[0] + fila, centro[1] + columna


def _guia(
    puntos: np.ndarray, ocupados: np.ndarray, dibujo: np.ndarray, esquina: Punto,
    centro: Punto, referencia: Punto,
) -> list[Punto] | None:
    """Puntos de la guía, vacía si la clave ya está al lado. None si no se puede llegar.

    No toca ni cruza nada de lo dibujado (`ocupados` lo incluye con un punto alrededor):
    si lo hay junto a la referencia, acaba antes.
    """
    camino = [p for p in segmento(centro, referencia) if not _en_zona(p, dibujo, esquina)]
    if any(puntos[p] for p in camino if p != referencia):
        return None
    libres = camino
    for n, punto in enumerate(camino):
        if ocupados[punto]:
            libres = camino[:n]
            break
    if len(camino) - len(libres) > CERCA:
        return None
    guia = libres[::-1][::2]
    return guia if len(guia) <= PUNTOS_GUIA else None


def _en_zona(punto: Punto, dibujo: np.ndarray, esquina: Punto) -> bool:
    """Si el punto está en el dibujo o en su margen."""
    return all(
        inicio - MARGEN <= p < inicio + largo + MARGEN
        for p, inicio, largo in zip(punto, esquina, dibujo.shape))
