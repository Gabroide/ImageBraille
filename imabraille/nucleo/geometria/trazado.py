"""Trazos de los elementos, en mm, y marcas táctiles sobre la malla."""

import math
from dataclasses import dataclass

import numpy as np

from imabraille.nucleo.funciones.simbolos import LARGO_FLECHA, Posicion
from imabraille.nucleo.funciones.ventana import Escala, Ventana

from .conicas import extension_conica, ramas
from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo, TipoLinea,
)

PASO_CURVA_MM = 0.5
RADIO_ANGULO_MM = 8.0
LADO_RECTO = 3  # puntos que mide el cuadrado del ángulo recto
ENTRE_TRAZOS = 3  # deja 2 puntos vacíos entre las marcas de un lado
MUESTRAS = 720
# Direcciones (fila, columna), desde la derecha y en el sentido de las agujas del reloj.
_OCHO = ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1))


@dataclass(frozen=True)
class Trazo:
    """Polilínea en mm de la malla. `recto` si es un solo segmento."""

    mm: np.ndarray
    cerrado: bool = False
    recto: bool = False


def contorno(elemento: Circular | Elipse, muestras: int = MUESTRAS) -> np.ndarray:
    """Puntos (x, y) de la curva, en unidades del plano."""
    if isinstance(elemento, Elipse):
        t = np.linspace(0, 2 * np.pi, muestras, endpoint=False)
        u, v = float(elemento.semieje_a) * np.cos(t), float(elemento.semieje_b) * np.sin(t)
        giro = math.radians(float(elemento.giro))
        x, y = u * np.cos(giro) - v * np.sin(giro), u * np.sin(giro) + v * np.cos(giro)
    else:
        desde = math.radians(float(elemento.inicio))
        t = np.linspace(
            desde, desde + math.radians(float(elemento.amplitud)), muestras,
            endpoint=elemento.abierto)
        x, y = float(elemento.radio) * np.cos(t), float(elemento.radio) * np.sin(t)
    curva = np.column_stack([x, y]) + en_decimal(elemento.centro)
    if isinstance(elemento, Circular) and elemento.abierto and elemento.rellenable:
        return np.vstack([curva, en_decimal(elemento.centro)])
    return curva


def en_decimal(punto: Punto | Rotulo) -> np.ndarray:
    return np.array([float(punto.x), float(punto.y)])


def extension(elemento: Elemento) -> np.ndarray:
    """Puntos del plano que deben caber en la página."""
    if isinstance(elemento, Punto | Rotulo):
        return np.array([en_decimal(elemento)])
    if isinstance(elemento, Conica):
        return extension_conica(elemento) + en_decimal(elemento.centro)
    if isinstance(elemento, Lineal):
        return np.array([en_decimal(elemento.inicio), en_decimal(elemento.fin)])
    if isinstance(elemento, Angulo):
        return np.array([en_decimal(p) for p in (elemento.vertice, elemento.uno, elemento.otro)])
    if isinstance(elemento, Poligono):
        return np.array([en_decimal(v) for v in elemento.vertices])
    return np.vstack([contorno(elemento), en_decimal(elemento.centro)])


def trazos(elemento: Elemento, escala: Escala) -> list[Trazo]:
    """Líneas del elemento, sin sus marcas. Los lados de un polígono van en orden."""
    def recto(p: np.ndarray, q: np.ndarray) -> Trazo:
        return Trazo(_a_mm(np.array([p, q]), escala), recto=True)

    if isinstance(elemento, Punto | Rotulo):
        return []
    if isinstance(elemento, Conica):
        centro, v = en_decimal(elemento.centro), escala.ventana
        esquinas = np.array([(x, y) for x in (v.x_min, v.x_max) for y in (v.y_min, v.y_max)])
        lejos = float(np.hypot(*(esquinas - centro).T).max())
        return [Trazo(_a_mm(rama + centro, escala)) for rama in ramas(elemento, lejos)]
    if isinstance(elemento, Lineal):
        extremos = en_decimal(elemento.inicio), en_decimal(elemento.fin)
        if elemento.infinita:
            extremos = _hasta_el_borde(*extremos, elemento.tipo, escala.ventana)
        return [recto(*extremos)]
    if isinstance(elemento, Angulo):
        v = en_decimal(elemento.vertice)
        lados = (elemento.uno, elemento.otro) if elemento.con_lados else ()
        return [recto(v, en_decimal(p)) for p in lados]
    if isinstance(elemento, Poligono):
        vertices = extension(elemento)
        return [recto(p, q) for p, q in zip(vertices, np.roll(vertices, -1, axis=0))]
    largo = np.hypot(*np.diff(contorno(elemento), axis=0).T).sum() * escala.mm_por_unidad_x
    curva = contorno(elemento, max(math.ceil(largo / PASO_CURVA_MM), 8) + 1)
    es_arco = isinstance(elemento, Circular) and elemento.abierto and not elemento.rellenable
    return [Trazo(_a_mm(curva, escala), cerrado=not es_arco)]


def _a_mm(puntos: np.ndarray, escala: Escala) -> np.ndarray:
    return escala.a_mm(puntos[:, 0], puntos[:, 1])


def _hasta_el_borde(
    p: np.ndarray, q: np.ndarray, tipo: TipoLinea, v: Ventana
) -> tuple[np.ndarray, np.ndarray]:
    """Extremos de la recta en la ventana; la semirrecta empieza en `p`.

    Si no pasa por ella, los puntos dados, que están fuera.
    """
    desde, hasta = (0.0 if tipo is TipoLinea.SEMIRRECTA else -math.inf), math.inf
    for inicio, paso, menor, mayor in zip(p, q - p, (v.x_min, v.y_min), (v.x_max, v.y_max)):
        if abs(paso) > 1e-12 * max(abs(q - p)):
            a, b = sorted(((menor - inicio) / paso, (mayor - inicio) / paso))
            desde, hasta = max(desde, a), min(hasta, b)
    if desde >= hasta:
        return p, q
    return p + desde * (q - p), p + hasta * (q - p)


def punta(extremo: Posicion, sentido: np.ndarray) -> list[Posicion]:
    """Punta de flecha como la de los ejes; `sentido` es (x, y) en mm, con y hacia abajo."""
    k = _octante(sentido)
    return [
        (extremo[0] + i * _OCHO[brazo % 8][0], extremo[1] + i * _OCHO[brazo % 8][1])
        for i in range(1, LARGO_FLECHA + 1) for brazo in (k + 3, k - 3)]


def marcas_de_lado(
    recorrido: list[Posicion], sentido: np.ndarray, iguales: int, paralelo: bool
) -> list[Posicion] | None:
    """Trazos perpendiculares en el centro del lado y, detrás, la flecha. None si no caben."""
    largo = ENTRE_TRAZOS * (iguales - 1) if iguales else 0
    if paralelo:
        largo += LARGO_FLECHA + (ENTRE_TRAZOS if iguales else 0)
    primero = (len(recorrido) - 1 - largo) // 2
    if primero < ENTRE_TRAZOS:
        return None
    lado = _OCHO[(_octante(sentido) + 2) % 8]
    puntos = []
    for i in range(iguales):
        fila, columna = recorrido[primero + i * ENTRE_TRAZOS]
        puntos += [(fila + s * lado[0], columna + s * lado[1]) for s in (-1, 1)]
    return puntos + (punta(recorrido[primero + largo], sentido) if paralelo else [])


def vertices_de_punta(puntos: list[Posicion]) -> list[Posicion]:
    """La línea quebrada que forman los puntos que da `punta`."""
    (f1, c1), (f2, c2) = puntos[0], puntos[2]
    return [puntos[-2], (2 * f1 - f2, 2 * c1 - c2), puntos[-1]]


def lineas_de_marcas(puntos: list[Posicion], iguales: int) -> list[list[Posicion]]:
    """Las líneas que forman los puntos que da `marcas_de_lado`."""
    lineas = [puntos[i:i + 2] for i in range(0, min(2 * iguales, len(puntos)), 2)]
    flecha = puntos[2 * iguales:]
    return [*lineas, *([vertices_de_punta(flecha)] if flecha else [])]


def _octante(sentido: np.ndarray) -> int:
    return round(math.atan2(sentido[1], sentido[0]) / (math.pi / 4)) % 8


def cuadrado_recto(
    vertice: np.ndarray, uno: np.ndarray, otro: np.ndarray, distancia: float
) -> np.ndarray:
    """Las dos caras del cuadrado que no están en los lados, en mm como los tres puntos."""
    u, v = (LADO_RECTO * distancia * _unitario(p - vertice) for p in (uno, otro))
    return np.array([vertice + u, vertice + u + v, vertice + v])


def arco_de_angulo(
    vertice: np.ndarray, uno: np.ndarray, otro: np.ndarray, distancia: float
) -> np.ndarray | None:
    """Arco del ángulo menor, más lejos del vértice si es muy agudo. None si no cabe."""
    u, v = _unitario(uno - vertice), _unitario(otro - vertice)
    abertura = math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v))
    radio = max(RADIO_ANGULO_MM, 3 * distancia / abs(abertura))
    if radio > min(np.hypot(*(uno - vertice)), np.hypot(*(otro - vertice))):
        return None
    desde = math.atan2(u[1], u[0])
    cuantos = math.ceil(radio * abs(abertura) / PASO_CURVA_MM) + 1
    t = np.linspace(desde, desde + abertura, cuantos)
    return vertice + radio * np.column_stack([np.cos(t), np.sin(t)])


def _unitario(v: np.ndarray) -> np.ndarray:
    return v / np.hypot(*v)


def en_orden(mm: np.ndarray) -> np.ndarray:
    """El segmento de izquierda a derecha o, si es vertical, de arriba abajo."""
    return np.array(sorted(np.round(mm, 6).tolist()))
