"""Lados y ángulos marcados de los elementos, y comprobación de los iguales y los paralelos."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import MN_, M_, unir
from .elementos import Angulo, Elemento, Lineal, Poligono, Punto, TipoLinea
from .propiedades import nombre_lado, nombre_vertice
from .trazado import en_decimal


@dataclass(frozen=True)
class Lado:
    """Segmento o lado de un polígono con sus marcas. `mide` es None en rectas y semirrectas."""

    numero: int
    nombre: str
    mide: float | None
    direccion: np.ndarray
    iguales: int
    paralelo: bool


@dataclass(frozen=True)
class Esquina:
    """Vértice con marca de ángulo y un punto de cada uno de sus lados."""

    nombre: str
    vertice: Punto
    uno: Punto
    otro: Punto
    recto: bool


def lados_de(elemento: Elemento, nombre: str) -> list[Lado]:
    """Lados rectos del elemento, que en los avisos se llama `nombre`."""
    if isinstance(elemento, Lineal):
        direccion = en_decimal(elemento.fin) - en_decimal(elemento.inicio)
        mide = float(elemento.largo) if elemento.tipo is TipoLinea.SEGMENTO else None
        return [Lado(0, nombre, mide, direccion, elemento.iguales, elemento.paralelo)]
    if not isinstance(elemento, Poligono):
        return []
    vertices = np.array([en_decimal(v) for v in elemento.vertices])
    direcciones = np.roll(vertices, -1, axis=0) - vertices
    iguales = elemento.iguales or (0,) * len(vertices)
    return [
        Lado(
            i, M_("{elemento}, lado {lado}", elemento=nombre, lado=nombre_lado(elemento, i)),
            float(largo), direccion, iguales[i], i in elemento.paralelos)
        for i, (largo, direccion) in enumerate(zip(elemento.lados, direcciones))]


def esquinas_de(elemento: Elemento, nombre: str) -> list[Esquina]:
    """Marcas de ángulo del elemento."""
    if isinstance(elemento, Angulo):
        return [Esquina(nombre, elemento.vertice, elemento.uno, elemento.otro, elemento.recto)]
    if not isinstance(elemento, Poligono):
        return []
    v = elemento.vertices
    return [
        Esquina(
            M_("{elemento}, vértice {vertice}", elemento=nombre,
               vertice=nombre_vertice(elemento, i)),
            v[i], v[i - 1], v[(i + 1) % len(v)], True)
        for i in elemento.rectos]


def avisos_de_marcas(marcados: Sequence[Lado]) -> Iterator[str]:
    """Lados con la misma marca que no miden lo mismo, y paralelas sin pareja."""
    for trazos in sorted({lado.iguales for lado in marcados if lado.iguales}):
        grupo = [lado for lado in marcados if lado.iguales == trazos]
        if any(abs(lado.mide - grupo[0].mide) > 1e-6 * grupo[0].mide for lado in grupo):
            yield MN_(
                "Llevan la misma marca, con {n} trazo, y no miden lo mismo: {lados}.",
                "Llevan la misma marca, con {n} trazos, y no miden lo mismo: {lados}.",
                trazos, lados=unir((lado.nombre for lado in grupo), "; "))
    paralelos = [lado for lado in marcados if lado.paralelo]
    for lado in paralelos:
        if not any(_paralelos(lado, otro) for otro in paralelos if otro is not lado):
            yield M_(
                "Lleva marca de paralelo y no hay otro marcado paralelo a él: {lado}.",
                lado=lado.nombre)


def _paralelos(uno: Lado, otro: Lado) -> bool:
    (a, b), (c, d) = uno.direccion, otro.direccion
    return abs(a * d - b * c) <= 1e-6 * float(np.hypot(a, b) * np.hypot(c, d))
