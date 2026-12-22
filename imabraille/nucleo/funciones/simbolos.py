"""Símbolos táctiles de una gráfica: puntos y ejes con marcas."""

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.vectorial import TipoSimbolo, Vectores

Posicion = tuple[int, int]

MARCA_CORTA, MARCA_LARGA = 1, 2  # puntos a cada lado del eje
LARGO_FLECHA = 2


@dataclass(frozen=True)
class Simbolo:
    """Dibujo centrado en un punto («X» es un punto) y puntos vacíos que deja alrededor."""

    dibujo: tuple[str, ...]
    margen: int

    def __post_init__(self) -> None:
        lado = len(self.dibujo)
        if lado % 2 == 0 or any(len(f) != lado or set(f) - set("X.") for f in self.dibujo):
            raise ValueError(M_("Un símbolo es un cuadrado de lado impar con «X» y «.»"))
        if self.margen < 0:
            raise ValueError(M_("El margen de un símbolo no puede ser negativo"))

    @property
    def matriz(self) -> np.ndarray:
        """Puntos del símbolo, como matriz booleana."""
        return np.array([[c == "X" for c in fila] for fila in self.dibujo])

    @property
    def radio(self) -> int:
        """Puntos desde el centro hasta el borde."""
        return len(self.dibujo) // 2


@dataclass(frozen=True)
class JuegoSimbolos:
    """Símbolos de una gráfica. La curva puede tocar el anillo por fuera, pero no los otros."""

    incluido: Simbolo = Simbolo(("XXX", "XXX", "XXX"), 1)
    excluido: Simbolo = Simbolo(("XXXXX", "X...X", "X...X", "X...X", "XXXXX"), 0)
    notable: Simbolo = Simbolo(("X.X", ".X.", "X.X"), 1)

    def tipo(self, simbolo: Simbolo) -> TipoSimbolo:
        """Cuál de ellos es."""
        return next(t for t in TipoSimbolo if getattr(self, t.name.lower()) is simbolo)


def colocar(malla: MallaPuntos, simbolo: Simbolo, fila: int, columna: int) -> None:
    """Dibuja el símbolo y borra lo que hubiera dentro y en su margen."""
    alcance = simbolo.radio + simbolo.margen
    for f in range(max(fila - alcance, 0), min(fila + alcance + 1, malla.filas)):
        for c in range(max(columna - alcance, 0), min(columna + alcance + 1, malla.columnas)):
            malla.quitar(f, c)
    for f, c in np.argwhere(simbolo.matriz):
        malla.poner(fila - simbolo.radio + int(f), columna - simbolo.radio + int(c))


def poner_eje(
    malla: MallaPuntos, horizontal: bool, posicion: int, origen: int, punta: int,
    marcas: Iterable[tuple[int, bool]],
) -> list[Posicion]:
    """Eje con flecha en `punta`. Devuelve los puntos de su línea, sin marcas ni flecha.

    `posicion` es su fila si es horizontal, o su columna; `origen`, `punta` y las marcas
    (dónde y si es larga) se miden a lo largo del eje.
    """
    def punto(a_lo_largo: int, al_lado: int = 0) -> Posicion:
        otro = posicion + al_lado
        return (otro, a_lo_largo) if horizontal else (a_lo_largo, otro)

    sentido = 1 if punta > origen else -1
    linea = [punto(i) for i in range(origen, punta + sentido, sentido)]
    puntos = list(linea)
    for i in range(1, LARGO_FLECHA + 1):
        puntos += [punto(punta - sentido * i, -i), punto(punta - sentido * i, i)]
    for donde, larga in marcas:
        for i in range(1, (MARCA_LARGA if larga else MARCA_CORTA) + 1):
            puntos += [punto(donde, -i), punto(donde, i)]
    for fila, columna in puntos:
        malla.poner(fila, columna)
    return linea


def apuntar_eje(
    vectores: Vectores, malla: MallaPuntos, horizontal: bool, posicion: float, origen: float,
    punta: float, marcas: Iterable[tuple[float, bool]],
) -> None:
    """Apunta la geometría de un eje como el de `poner_eje`, con lugares que no son enteros."""
    paso, sentido = malla.pagina.distancia_mm, 1 if punta > origen else -1

    def trazo(*vertices: tuple[float, float]) -> None:
        """Vértices a lo largo del eje y a su lado."""
        lugares = np.array([
            (a, posicion + b) if horizontal else (posicion + b, a) for a, b in vertices])
        cerca = [
            punto for p, q in zip(lugares, lugares[1:])
            for punto in np.linspace(p, q, int(np.abs(q - p).max()) + 1)]
        vectores.trazo(lugares * paso, [(round(y), round(x)) for x, y in cerca])

    trazo((origen, 0), (punta, 0))
    atras = punta - sentido * LARGO_FLECHA
    trazo((atras, -LARGO_FLECHA), (punta, 0), (atras, LARGO_FLECHA))
    for donde, larga in marcas:
        largo = MARCA_LARGA if larga else MARCA_CORTA
        trazo((donde, -largo), (donde, largo))
