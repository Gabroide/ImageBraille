"""Puntos de corte entre cada par de funciones de una gráfica."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import combinations, pairwise

import numpy as np
from sympy import Expr, Rational

from .apartados import unir
from .modelo import Funcion, Grafica, Tramo
from .numerico import funcion_numerica, muestrear
from .numeros import CERO, INFINITO, MENOS_INFINITO, Valor, mismo, valor_exacto
from .puntos import ClasePunto, PuntoNotable, valor_de
from .restricciones import rama, restricciones
from .resultados import Intervalo, Punto
from .simbolico import Calculo, ordenar

_MUESTRAS = 200
_CASI_CERO = 1e-6


@dataclass(frozen=True)
class CortesPar:
    """Cortes de dos funciones, de izquierda a derecha, e intervalos donde son iguales.

    `completo` es False si se han buscado con el método numérico y podría faltar alguno.
    """

    claves: tuple[str, str]
    puntos: tuple[Punto, ...]
    coincidencias: tuple[Intervalo, ...] = ()
    completo: bool = True


def hallar_cortes(
    grafica: Grafica, desde: float = -math.inf, hasta: float = math.inf
) -> tuple[CortesPar, ...]:
    """Cortes de cada par de funciones con x entre `desde` y `hasta`, incluidos."""
    calculo = Calculo()
    return tuple(
        _Par(uno.funcion, otro.funcion, calculo).cortar(_borde(desde), _borde(hasta))
        for uno, otro in combinations(grafica.curvas, 2)
    )


def _borde(x: float) -> Valor:
    if math.isinf(x):
        return INFINITO if x > 0 else MENOS_INFINITO
    return valor_exacto(Rational(repr(float(x))))


class _Par:
    def __init__(self, uno: Funcion, otro: Funcion, calculo: Calculo) -> None:
        self._uno, self._otro, self._calculo = uno, otro, calculo
        self._xs: list[Valor] = []
        self._dudosos: list[Valor] = []  # bordes, donde hay que comprobar las dos funciones
        self._iguales: list[Intervalo] = []
        self._completo = True

    def cortar(self, desde: Valor, hasta: Valor) -> CortesPar:
        for a in self._uno.tramos:
            for b in self._otro.tramos:
                inferior = max(_limites(a)[0], _limites(b)[0], desde, key=_numero)
                superior = min(_limites(a)[1], _limites(b)[1], hasta, key=_numero)
                if inferior.aproximado <= superior.aproximado:
                    self._dudosos += [inferior, superior]
                if inferior.aproximado < superior.aproximado:
                    self._tramos(a, b, inferior, superior)
        bordes = [x for x in ordenar(self._dudosos) if not x.es_infinito and self._coinciden(x)]
        iguales = unir([*self._iguales, *(Intervalo(x, x, True, True) for x in bordes)])
        iguales = tuple(i for i in iguales if not mismo(i.inferior, i.superior))
        puntos = [
            Punto(x, _sin_ruido(y)) for x in ordenar(map(self._afinar, [*self._xs, *bordes]))
            if not any(_dentro(x, i) for i in iguales)
            and (y := valor_de(self._uno, x)) is not None
        ]
        return CortesPar(
            (self._uno.nombre, self._otro.nombre), tuple(puntos), iguales, self._completo)

    def _tramos(self, a: Tramo, b: Tramo, inferior: Valor, superior: Valor) -> None:
        """Divide el intervalo donde cambia el dominio o la fórmula de alguna de las dos."""
        partes = [restricciones(t.expresion) for t in (a, b)]
        condiciones = [c for cs, _ in partes for c in cs]
        criticas = [c.expresion for c in condiciones] + [e for _, es in partes for e in es]
        divisiones: list[Valor] = []
        for expresion in dict.fromkeys(criticas):
            divisiones += self._ceros(expresion, inferior, superior)
        self._dudosos += divisiones
        for p, q in pairwise([inferior, *ordenar(divisiones), superior]):
            xs = muestrear(p.aproximado, q.aproximado, _MUESTRAS)
            if not xs.size or not all(c.cumple_entre(xs) for c in condiciones):
                continue
            diferencia = rama(a.expresion, xs) - rama(b.expresion, xs)
            valores = funcion_numerica(diferencia)(xs)
            if np.nanmax(np.abs(valores), initial=0) < 1e-9 and (
                diferencia == 0 or self._calculo.es_cero(diferencia)
            ):
                self._iguales.append(Intervalo(p, q))
            else:
                self._xs += self._ceros(diferencia, p, q)

    def _ceros(self, expresion: Expr, inferior: Valor, superior: Valor) -> tuple[Valor, ...]:
        ceros = self._calculo.ceros(expresion, inferior, superior, tangentes=True)
        self._completo &= ceros.completo
        return ceros.valores

    def _afinar(self, x: Valor) -> Valor:
        """El 0 exacto, si el método numérico ha dado un número casi igual."""
        casi = x.exacto is None and abs(x.aproximado) < _CASI_CERO
        return CERO if casi and self._coinciden(CERO) else x

    def _coinciden(self, x: Valor) -> bool:
        uno, otro = valor_de(self._uno, x), valor_de(self._otro, x)
        return uno is not None and otro is not None and mismo(uno, otro)


def _sin_ruido(y: Valor) -> Valor:
    """El borde de la ventana puede ser un decimal casi igual a un cero de la función."""
    return CERO if abs(y.aproximado) < 1e-9 else y


def _limites(tramo: Tramo) -> tuple[Valor, Valor]:
    return valor_exacto(tramo.inferior.valor), valor_exacto(tramo.superior.valor)


def _numero(valor: Valor) -> float:
    return valor.aproximado


def _dentro(x: Valor, intervalo: Intervalo) -> bool:
    return (
        intervalo.inferior.aproximado < x.aproximado < intervalo.superior.aproximado
        or (intervalo.incluye_inferior and mismo(x, intervalo.inferior))
        or (intervalo.incluye_superior and mismo(x, intervalo.superior))
    )


def puntos_de_corte(cortes: Sequence[CortesPar]) -> list[PuntoNotable]:
    """Uno por lugar, con las claves de todas las funciones que pasan por él."""
    hallados: list[PuntoNotable] = []
    for par in cortes:
        for punto in par.puntos:
            for i, previo in enumerate(hallados):
                if mismo(previo.x, punto.x) and mismo(previo.y, punto.y):
                    claves = tuple(sorted({*previo.claves, *par.claves}))
                    hallados[i] = replace(previo, claves=claves)
                    break
            else:
                hallados.append(
                    PuntoNotable(punto.x, punto.y, (ClasePunto.CORTE,), claves=par.claves))
    return hallados
