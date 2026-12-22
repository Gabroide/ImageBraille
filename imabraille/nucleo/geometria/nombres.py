"""Lugares de una figura que llevan clave: puntos, vértices, centros y elementos con nombre."""

from dataclasses import dataclass

import numpy as np

from imabraille.nucleo.funciones.ventana import Escala

from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo, TipoConica,
)
from .trazado import RADIO_ANGULO_MM, en_decimal, trazos

ARRIBA = np.array([0.0, -1.0])


@dataclass(frozen=True)
class Lugar:
    """Lo que nombra la clave, dónde está y hacia dónde se aparta la clave, en mm de la malla."""

    que: str  # clave de su texto
    nombre: str
    mm: np.ndarray
    hacia: np.ndarray


@dataclass(frozen=True)
class ClaveFigura:
    """Clave, lo que nombra («vertice», como clave de texto, y «A») y el punto donde está eso."""

    clave: str
    que: str
    nombre: str
    fila: int
    columna: int


def lugares(elemento: Elemento, escala: Escala) -> list[Lugar]:
    """Los que tienen nombre, en el orden en que se dan."""
    if isinstance(elemento, Punto):
        hallados = [Lugar("punto", elemento.nombre, en_mm(elemento, escala), ARRIBA)]
    elif isinstance(elemento, Rotulo):
        hallados = [Lugar("rotulo", elemento.texto, en_mm(elemento, escala), 0 * ARRIBA)]
    elif isinstance(elemento, Conica):
        hallados = _de_conica(elemento, escala)
    elif isinstance(elemento, Lineal):
        hallados = _de_lineal(elemento, escala)
    elif isinstance(elemento, Poligono):
        hallados = _de_poligono(elemento, escala)
    elif isinstance(elemento, Angulo):
        hallados = _de_angulo(elemento, escala)
    else:
        hallados = _de_curva(elemento, escala)
    return [lugar for lugar in hallados if lugar.nombre]


def en_mm(punto: Punto | Rotulo, escala: Escala) -> np.ndarray:
    """Posición (x, y) en mm de la malla."""
    x, y = en_decimal(punto)
    return escala.a_mm(np.array([x]), np.array([y]))[0]


def _de_lineal(e: Lineal, escala: Escala) -> list[Lugar]:
    p, q = en_mm(e.inicio, escala), en_mm(e.fin, escala)
    u = _unitario(q - p)
    al_lado = np.array([u[1], -u[0]])  # encima de una línea horizontal
    if not e.infinita:
        extremos, donde = (-u, u), (p + q) / 2
    else:  # lejos de los puntos que la definen y de la flecha
        a, b = trazos(e, escala)[0].mm
        extremos, donde = (al_lado, al_lado), a + 0.85 * (b - a)
    return [
        Lugar("punto", e.inicio.nombre, p, extremos[0]),
        Lugar("punto", e.fin.nombre, q, extremos[1]),
        Lugar(e.tipo.value, e.nombre, donde, al_lado)]


def _de_poligono(e: Poligono, escala: Escala) -> list[Lugar]:
    vertices = [en_mm(v, escala) for v in e.vertices]
    n = len(vertices)
    hallados = []
    for i, (v, vertice) in enumerate(zip(vertices, e.vertices)):
        fuera = -_unitario(vertices[i - 1] - v) - _unitario(vertices[(i + 1) % n] - v)
        if float(e.angulos[i]) > 180:
            fuera = -fuera
        hallados.append(Lugar("vertice", vertice.nombre, v, _unitario(fuera)))
    dentro = ARRIBA if e.marcar_centro else 0 * ARRIBA
    hallados.append(Lugar("poligono_clave", e.nombre, en_mm(e.centro, escala), dentro))
    return hallados


def _de_curva(e: Circular | Elipse, escala: Escala) -> list[Lugar]:
    """La clave de la curva, por fuera: arriba a la derecha o, en un arco, en su mitad."""
    centro, curva = en_mm(e.centro, escala), trazos(e, escala)[0].mm
    if isinstance(e, Circular) and e.abierto:
        borde = curva[len(curva) // 2]
    else:
        borde = curva[np.argmax(curva[:, 0] - curva[:, 1])]
    que = "elipse" if isinstance(e, Elipse) else e.tipo.value
    return [
        Lugar("centro", e.centro.nombre, centro, ARRIBA),
        Lugar(que, e.nombre, borde, _unitario(borde - centro))]


def _de_conica(e: Conica, escala: Escala) -> list[Lugar]:
    """La clave de la curva, junto a su vértice, por fuera."""
    centro, rama = en_mm(e.centro, escala), trazos(e, escala)[0].mm
    medio = len(rama) // 2
    fuera = _unitario(2 * rama[medio] - rama[medio - 9] - rama[medio + 9])
    que = "vertice" if e.tipo is TipoConica.PARABOLA else "centro"
    return [
        Lugar(que, e.centro.nombre, centro, ARRIBA),
        Lugar(e.tipo.value, e.nombre, rama[medio], fuera)]


def _de_angulo(e: Angulo, escala: Escala) -> list[Lugar]:
    """La clave del ángulo, en su bisectriz y más allá del arco."""
    v, uno, otro = (en_mm(p, escala) for p in (e.vertice, e.uno, e.otro))
    u, w = _unitario(uno - v), _unitario(otro - v)
    dentro = _unitario(u + w) if np.hypot(*(u + w)) > 1e-6 else np.array([u[1], -u[0]])
    hallados = [Lugar("angulo", e.nombre, v + RADIO_ANGULO_MM * dentro, dentro)]
    if e.con_lados:
        hallados += [
            Lugar("punto", p.nombre, mm, hacia)
            for p, mm, hacia in ((e.vertice, v, -dentro), (e.uno, uno, u), (e.otro, otro, w))]
    return hallados


def _unitario(v: np.ndarray) -> np.ndarray:
    largo = np.hypot(*v)
    return v / largo if largo > 1e-9 else ARRIBA
