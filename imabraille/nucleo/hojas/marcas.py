"""Lo que se añade a cada hoja para montarlas: marcas de unión, número y esquina de orientación.

Nada pisa el dibujo: si no hay sitio, no se pone y se avisa.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

import cv2
import numpy as np

from imabraille.i18n import MN_, M_, Mensaje
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM, letras
from imabraille.nucleo.legibilidad.origen import Punto
from imabraille.nucleo.malla import MallaPuntos

from .division import Division, Hoja

# Trazos de cada borde compartido y puntos de cada uno.
MARCAS_POR_BORDE = 3
LARGO_MARCA = 3
LADO_ESQUINA = 5
# El número va dentro de la esquina, con un punto vacío entre los dos.
SITIO_NUMERO = 2
# A las distancias sin letras, de un punto del número al siguiente: deja 2 vacíos.
PASO_NUMERO = 3


@dataclass(frozen=True)
class Marcas:
    """Puntos de la malla grande que se añaden a cada hoja, por su número.

    `unidas` son los pares de hojas con alguna marca de unión y `sin_numero`, los avisos de las
    hojas en las que no cabe su número, que también están en `avisos`.
    """

    puntos: dict[int, frozenset[Punto]]
    unidas: frozenset[tuple[int, int]] = frozenset()
    avisos: tuple[Mensaje, ...] = ()
    sin_numero: tuple[Mensaje, ...] = field(default=())


def dibujo_numero(numero: int, distancia_mm: float, tabla: Tabla) -> np.ndarray:
    """Número braille o, a las distancias sin letras, tantos puntos en fila como diga.

    Lanza `ErrorTraduccion` si no se puede pasar a braille.
    """
    if distancia_mm == DISTANCIA_LETRAS_MM:
        return letras(str(numero), tabla)
    dibujo = np.zeros((1, PASO_NUMERO * (numero - 1) + 1), dtype=bool)
    dibujo[0, ::PASO_NUMERO] = True
    return dibujo


def con_margen(puntos: np.ndarray) -> np.ndarray:
    """Los puntos y los que los rodean, donde no se puede poner nada."""
    return cv2.dilate(puntos.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)


def colocar_marcas(
    malla: MallaPuntos, division: Division, tabla: Tabla, uniones: bool = True,
    numeros: bool = True,
) -> Marcas:
    """Esquina de todas las hojas y, si se piden, sus números y las marcas de unión."""
    dibujo = con_margen(malla.matriz)
    puntos: dict[int, set[Punto]] = {hoja.numero: set() for hoja in division.hojas}
    avisos, sin_numero = [], []
    for hoja in division.hojas:
        fila, columna = hoja.zona.fila0, hoja.zona.columna0
        esquina = {(fila + n, columna) for n in range(LADO_ESQUINA)}
        esquina |= {(fila, columna + n) for n in range(LADO_ESQUINA)}
        if _caben(esquina, dibujo):
            puntos[hoja.numero] |= esquina
        else:
            avisos.append(M_(
                "La hoja {hoja} no lleva la esquina de orientación: el dibujo ocupa su sitio.",
                hoja=hoja.numero))
        if numeros:
            signo = dibujo_numero(hoja.numero, malla.pagina.distancia_mm, tabla)
            fila, columna = fila + SITIO_NUMERO, columna + SITIO_NUMERO
            alto, ancho = signo.shape
            # Fuera de la hoja no hay sitio; dentro, tampoco puede haber dibujo entre sus puntos.
            if (fila + alto - 1 <= hoja.zona.fila1 and columna + ancho - 1 <= hoja.zona.columna1
                    and not dibujo[fila:fila + alto, columna:columna + ancho].any()):
                puntos[hoja.numero] |= {
                    (fila + f, columna + c) for f, c in np.argwhere(signo).tolist()}
            else:
                sin_numero.append(M_(
                    "La hoja {hoja} no lleva su número: el dibujo ocupa su sitio.",
                    hoja=hoja.numero))
    avisos += sin_numero
    unidas = set()
    if uniones:
        puestos = malla.matriz.copy()
        _anadir(puestos, (p for suyos in puntos.values() for p in suyos))
        for una, otra in _vecinas(division):
            faltan = _unir(una, otra, division, puestos, puntos)
            if faltan < MARCAS_POR_BORDE:
                unidas.add((una.numero, otra.numero))
            if faltan:
                avisos.append(MN_(
                    "Falta {n} marca de unión entre las hojas {una} y {otra}: el dibujo no deja "
                    "sitio.",
                    "Faltan {n} marcas de unión entre las hojas {una} y {otra}: el dibujo no deja "
                    "sitio.", faltan, una=una.numero, otra=otra.numero))
    return Marcas(
        {numero: frozenset(suyos) for numero, suyos in puntos.items()}, frozenset(unidas),
        tuple(avisos), tuple(sin_numero))


def _vecinas(division: Division) -> Iterator[tuple[Hoja, Hoja]]:
    """Cada hoja con la de su derecha y la de debajo."""
    for hoja in division.hojas:
        for lugar in ((hoja.fila, hoja.columna + 1), (hoja.fila + 1, hoja.columna)):
            otra = division.hoja(*lugar)
            if otra is not None:
                yield hoja, otra


def _unir(
    una: Hoja, otra: Hoja, division: Division, puestos: np.ndarray, puntos: dict[int, set[Punto]]
) -> int:
    """Pone los trazos de un borde compartido y devuelve cuántos no caben.

    Cada uno busca el sitio más cercano al centro de su tercio del borde. No se usan las franjas
    que se repiten en otra fila o columna de hojas, porque allí faltarían.
    """
    al_lado = una.fila == otra.fila
    if al_lado:
        fin, inicio = una.zona.columna1, otra.zona.columna0
        lugar, ultimo = una.fila, division.cuadricula.filas - 1
        desde, hasta = una.zona.fila0, una.zona.fila1
    else:
        fin, inicio = una.zona.fila1, otra.zona.fila0
        lugar, ultimo = una.columna, division.cuadricula.columnas - 1
        desde, hasta = una.zona.columna0, una.zona.columna1
    desde += division.solape if lugar else 0
    hasta -= division.solape if lugar < ultimo else 0
    en_una, en_otra = _travesia(fin, inicio)
    largo = hasta - desde + 1
    faltan = 0
    for n in range(MARCAS_POR_BORDE):
        tercio = range(
            desde + n * largo // MARCAS_POR_BORDE, desde + (n + 1) * largo // MARCAS_POR_BORDE)
        centro = (tercio.start + tercio.stop - 1) / 2
        ocupados = con_margen(puestos)
        for a_lo_largo in sorted(tercio, key=lambda p: abs(p - centro)):
            trazos = [
                {(a_lo_largo, p) if al_lado else (p, a_lo_largo) for p in travesia}
                for travesia in (en_una, en_otra)]
            if _caben(trazos[0] | trazos[1], ocupados):
                puntos[una.numero] |= trazos[0]
                puntos[otra.numero] |= trazos[1]
                _anadir(puestos, trazos[0] | trazos[1])
                break
        else:
            faltan += 1
    return faltan


def _travesia(fin: int, inicio: int) -> tuple[range, range]:
    """Posiciones de un trazo perpendicular al borde en la hoja que acaba y en la que empieza.

    Son las mismas si cabe en la franja repetida. Si no, un trazo continúa el otro.
    """
    solape = fin - inicio + 1
    if solape >= LARGO_MARCA:
        primero = inicio + (solape - LARGO_MARCA) // 2
        return (range(primero, primero + LARGO_MARCA),) * 2
    return range(fin - LARGO_MARCA + 1, fin + 1), range(inicio, inicio + LARGO_MARCA)


def _caben(puntos: Iterable[Punto], ocupados: np.ndarray) -> bool:
    return not any(ocupados[punto] for punto in puntos)


def _anadir(matriz: np.ndarray, puntos: Iterable[Punto]) -> None:
    for punto in puntos:
        matriz[punto] = True
