"""Paso de líneas detectadas (px) a puntos de la malla, sin huecos ni escalones dobles."""

from dataclasses import dataclass

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.linea import Linea
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

# Tolerancia de simplificación en distancias entre puntos de la malla.
TOLERANCIA_MALLA = 0.5
# Radio, en puntos, alrededor de un contacto entre líneas donde no se avisa.
RADIO_CONTACTO = 3

Punto = tuple[int, int]


@dataclass(frozen=True)
class Aviso:
    """Zona donde dos líneas distintas quedan separadas por un solo punto vacío."""

    lineas: tuple[str, str]
    fila: int
    columna: int
    puntos: int


@dataclass(frozen=True)
class Conversion:
    """Malla generada, líneas que producen cada punto y avisos de líneas muy juntas."""

    malla: MallaPuntos
    origen: dict[Punto, frozenset[str]]
    avisos: tuple[Aviso, ...]


def convertir(lineas: list[Linea], encaje: Encaje, pagina: Pagina) -> Conversion:
    """Lleva cada línea a la malla con puntos contiguos y de un solo punto de grosor."""
    malla = MallaPuntos(pagina)
    origen: dict[Punto, set[str]] = {}
    recorridos: dict[str, list[Punto]] = {}
    for linea in lineas:
        recorrido = recorrido_en_malla(linea, encaje, malla)
        recorridos[linea.identificador] = recorrido
        for fila, columna in recorrido:
            malla.poner(fila, columna)
            origen.setdefault((fila, columna), set()).add(linea.identificador)
    congelado = {punto: frozenset(ids) for punto, ids in origen.items()}
    return Conversion(malla, congelado, tuple(separaciones(recorridos, malla.filas, malla.columnas)))


def recorrido_en_malla(linea: Linea, encaje: Encaje, malla: MallaPuntos) -> list[Punto]:
    """Puntos (fila, columna) de la línea, en orden, contiguos en 8 direcciones."""
    en_mm = np.array([encaje.a_mm(x, y) for x, y in linea.puntos])
    return recorrido_de_mm(en_mm, malla, linea.cerrada)


def recorrido_de_mm(puntos_mm: np.ndarray, malla: MallaPuntos, cerrada: bool = False) -> list[Punto]:
    """Como `recorrido_en_malla`, para una polilínea (x, y) en mm de la malla."""
    en_malla = (puntos_mm / malla.pagina.distancia_mm).astype(np.float32)
    simples = cv2.approxPolyDP(en_malla.reshape(-1, 1, 2), TOLERANCIA_MALLA, cerrada)
    vertices = [_vertice(malla, x, y) for x, y in simples.reshape(-1, 2)]
    if cerrada:
        vertices.append(vertices[0])
    recorrido: list[Punto] = [vertices[0]]
    for inicio, fin in zip(vertices, vertices[1:]):
        for punto in segmento(inicio, fin)[1:]:
            _anadir_sin_escalon(recorrido, punto)
    if cerrada and len(recorrido) >= 4 and _vecinos(recorrido[-2], recorrido[1]):
        recorrido = recorrido[1:-1] + [recorrido[1]]
    return recorrido


def _vertice(malla: MallaPuntos, x: float, y: float) -> Punto:
    """Punto de la malla más cercano a (x, y) en distancias, dentro de la malla."""
    paso = malla.pagina.distancia_mm
    x = min(max(float(x), 0.0), malla.columnas - 1.0)
    y = min(max(float(y), 0.0), malla.filas - 1.0)
    punto = malla.mm_a_punto(x * paso, y * paso)
    if punto is None:
        raise ValueError(M_("Vértice fuera de la malla: ({x}, {y}).", x=x, y=y))
    return punto


def segmento(inicio: Punto, fin: Punto) -> list[Punto]:
    """Bresenham entre dos puntos (fila, columna), extremos incluidos."""
    f0, c0 = inicio
    f1, c1 = fin
    df, dc = abs(f1 - f0), abs(c1 - c0)
    sf, sc = (1 if f1 > f0 else -1), (1 if c1 > c0 else -1)
    error = dc - df
    puntos = [(f0, c0)]
    while (f0, c0) != (f1, c1):
        doble = 2 * error
        if doble > -df:
            error -= df
            c0 += sc
        if doble < dc:
            error += dc
            f0 += sf
        puntos.append((f0, c0))
    return puntos


def _vecinos(a: Punto, b: Punto) -> bool:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= 1


def _anadir_sin_escalon(recorrido: list[Punto], punto: Punto) -> None:
    """Añade el punto; si el anterior es una esquina innecesaria, la quita.

    Si la línea vuelve por donde ha venido, el anterior no es una esquina, sino la punta.
    """
    if punto == recorrido[-1]:
        return
    if len(recorrido) >= 2 and recorrido[-2] != punto and _vecinos(recorrido[-2], punto):
        recorrido.pop()
    if punto != recorrido[-1]:
        recorrido.append(punto)


def separaciones(
    recorridos: dict[str, list[Punto]], filas: int, columnas: int
) -> list[Aviso]:
    """Zonas con un solo punto vacío entre dos líneas, lejos de donde se tocan."""
    cajas = {i: _caja(r) for i, r in recorridos.items() if r}
    ids = list(cajas)
    avisos: list[Aviso] = []
    margen = 2 + RADIO_CONTACTO
    for n, uno in enumerate(ids):
        for otro in ids[n + 1:]:
            f0, c0 = np.maximum(cajas[uno][:2], cajas[otro][:2]) - margen
            f1, c1 = np.minimum(cajas[uno][2:], cajas[otro][2:]) + margen
            if f0 > f1 or c0 > c1:
                continue
            f0, c0 = max(int(f0), 0), max(int(c0), 0)
            f1, c1 = min(int(f1), filas - 1), min(int(c1), columnas - 1)
            a = _mascara(recorridos[uno], f0, c0, f1, c1)
            b = _mascara(recorridos[otro], f0, c0, f1, c1)
            avisos += _zonas(a, b, (uno, otro), f0, c0)
    return avisos


def _caja(recorrido: list[Punto]) -> np.ndarray:
    puntos = np.array(recorrido)
    return np.concatenate([puntos.min(axis=0), puntos.max(axis=0)])


def _mascara(recorrido: list[Punto], f0: int, c0: int, f1: int, c1: int) -> np.ndarray:
    mascara = np.zeros((f1 - f0 + 1, c1 - c0 + 1), np.uint8)
    for fila, columna in recorrido:
        if f0 <= fila <= f1 and c0 <= columna <= c1:
            mascara[fila - f0, columna - c0] = 1
    return mascara


def _dilatar(mascara: np.ndarray, radio: int) -> np.ndarray:
    return cv2.dilate(mascara, np.ones((2 * radio + 1, 2 * radio + 1), np.uint8))


def _zonas(
    a: np.ndarray, b: np.ndarray, par: tuple[str, str], f0: int, c0: int
) -> list[Aviso]:
    contacto = b & _dilatar(a, 1)
    cerca = b & _dilatar(a, 2) & (1 - _dilatar(a, 1)) & (1 - _dilatar(contacto, RADIO_CONTACTO))
    cantidad, etiquetas = cv2.connectedComponents(_dilatar(cerca, 1), connectivity=8)
    avisos = []
    for etiqueta in range(1, cantidad):
        filas, columnas = np.nonzero((etiquetas == etiqueta) & (cerca == 1))
        if filas.size:
            medio = filas.size // 2
            avisos.append(
                Aviso(par, int(filas[medio]) + f0, int(columnas[medio]) + c0, int(filas.size))
            )
    return avisos
