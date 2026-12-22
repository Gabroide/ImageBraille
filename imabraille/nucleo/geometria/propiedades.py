"""Longitudes, ángulos, perímetros y áreas de cada elemento, exactos si es posible."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from sympy import Expr, elliptic_e, pi

from imabraille.nucleo.funciones.numeros import Valor

from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, TipoCircular, TipoConica,
)
from .exactos import a_valor, es_cero, reducir


class Medida(Enum):
    """Qué se mide. El valor es también la clave de su texto."""

    LONGITUD = "longitud"
    LADO = "lado"
    LADOS = "lados"  # todos miden lo mismo
    ANGULO = "angulo_en"
    ANGULOS = "angulos"
    AMPLITUD = "amplitud"
    RADIO = "radio"
    ARCO = "longitud_arco"
    SEMIEJE_A = "semieje_a"
    SEMIEJE_B = "semieje_b"
    FOCAL = "focal"
    PERIMETRO = "perimetro"
    AREA = "area"


@dataclass(frozen=True)
class Propiedad:
    """Medida de un elemento; `de` es el lado o el vértice: «AB», «C» o, sin nombres, «1»."""

    medida: Medida
    valor: Valor
    de: str = ""


def propiedades(elemento: Elemento) -> tuple[Propiedad, ...]:
    """Las del elemento. Un punto, un rótulo, una recta y una semirrecta no tienen."""
    if isinstance(elemento, Lineal) and not elemento.infinita:
        medidas = [(Medida.LONGITUD, elemento.largo)]
    elif isinstance(elemento, Poligono):
        return _de_poligono(elemento)
    elif isinstance(elemento, Circular):
        medidas = _de_circular(elemento)
    elif isinstance(elemento, Elipse):
        a, b = elemento.semieje_a, elemento.semieje_b
        medidas = [
            (Medida.SEMIEJE_A, a), (Medida.SEMIEJE_B, b), (Medida.PERIMETRO, _contorno(a, b)),
            (Medida.AREA, reducir(pi * a * b))]
    elif isinstance(elemento, Conica):
        medidas = [(Medida.FOCAL, elemento.semieje_a)]
        if elemento.tipo is TipoConica.HIPERBOLA:
            medidas = [
                (Medida.SEMIEJE_A, elemento.semieje_a), (Medida.SEMIEJE_B, elemento.semieje_b)]
    elif isinstance(elemento, Angulo):
        medidas = [(Medida.AMPLITUD, elemento.grados)]
    else:
        medidas = []
    return tuple(Propiedad(medida, a_valor(numero)) for medida, numero in medidas)


def nombre_lado(poligono: Poligono, i: int) -> str:
    """«AB» o, si los vértices no tienen nombre, el número del lado."""
    n = len(poligono.vertices)
    return (poligono.vertices[i].nombre + poligono.vertices[(i + 1) % n].nombre) or str(i + 1)


def nombre_vertice(poligono: Poligono, i: int) -> str:
    """«A» o el número del vértice."""
    return poligono.vertices[i].nombre or str(i + 1)


def _de_poligono(p: Poligono) -> tuple[Propiedad, ...]:
    halladas: list[Propiedad] = []
    for numeros, uno, todos, nombrar in (
        (p.lados, Medida.LADO, Medida.LADOS, nombre_lado),
        (p.angulos, Medida.ANGULO, Medida.ANGULOS, nombre_vertice),
    ):
        if _iguales(numeros):
            halladas.append(Propiedad(todos, a_valor(numeros[0])))
        else:
            halladas += [Propiedad(uno, a_valor(x), nombrar(p, i)) for i, x in enumerate(numeros)]
    halladas.append(Propiedad(Medida.PERIMETRO, a_valor(reducir(sum(p.lados)))))
    return (*halladas, Propiedad(Medida.AREA, a_valor(p.area)))


def _de_circular(c: Circular) -> list[tuple[Medida, Expr]]:
    arco = reducir(pi * c.radio * c.amplitud / 180)
    area = reducir(pi * c.radio**2 * c.amplitud / 360)
    medidas = [(Medida.RADIO, c.radio)]
    if not c.abierto:
        medidas.append((Medida.LONGITUD, arco))
    else:
        medidas += [(Medida.AMPLITUD, c.amplitud), (Medida.ARCO, arco)]
    if c.tipo is TipoCircular.SECTOR:
        medidas.append((Medida.PERIMETRO, reducir(arco + 2 * c.radio)))
    if c.rellenable:
        medidas.append((Medida.AREA, area))
    return medidas


def _contorno(a: Expr, b: Expr) -> Expr:
    """Longitud de la elipse: solo es exacta si es una circunferencia."""
    if es_cero(a - b, float(a)):
        return reducir(2 * pi * a)
    mayor, menor = (a, b) if a > b else (b, a)
    return (4 * mayor * elliptic_e(1 - menor**2 / mayor**2)).evalf(30)


def _iguales(numeros: Sequence[Expr]) -> bool:
    return all(es_cero(n - numeros[0], float(numeros[0])) for n in numeros)
