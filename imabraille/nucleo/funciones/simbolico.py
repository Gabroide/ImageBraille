"""Cálculos con sympy, con límite de tiempo, comprobados y con respaldo numérico."""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np
from sympy import AccumBounds, EmptySet, Expr, FiniteSet, Integer, Interval, Poly, cos, diff
from sympy import fraction, limit, periodicity, real_roots, simplify, sin, solveset, tan, together
from sympy.polys.polyerrors import PolynomialError

from imabraille.i18n import M_
from .limite_tiempo import Ejecutor, OperacionFallida, TiempoAgotado
from .numerico import (
    ceros_por_signo, evaluar_preciso, funcion_numerica, limite_numerico, muestrear,
)
from .numeros import CERO, Valor, mismo, valor_aproximado, valor_exacto
from .operaciones import X

MAX_AGOTADOS = 3  # después de tantas esperas, el resto del estudio es numérico
_OSCILA = "oscila"
_ejecutor = Ejecutor(__name__)


@dataclass(frozen=True)
class Ceros:
    """Ceros en orden. `completo` es False si se han buscado con el método numérico."""

    valores: tuple[Valor, ...]
    completo: bool


class Calculo:
    """Operaciones de un estudio: primero con sympy y, si falla o tarda, numéricas."""

    def __init__(self) -> None:
        self._agotados = 0

    def intentar(self, funcion: Callable[..., Any], *argumentos: Any) -> Any:
        """Resultado en el proceso auxiliar, o None si falla o no termina a tiempo."""
        if self._agotados >= MAX_AGOTADOS:
            return None
        try:
            return _ejecutor.ejecutar(funcion, *argumentos)
        except TiempoAgotado:
            self._agotados += 1
        except OperacionFallida:
            pass
        return None

    def derivadas(self, f: Expr, inferior: float, superior: float) -> tuple[Expr, Expr, Expr]:
        """f, f′ y f″, simplificadas si se puede."""
        primera = diff(f, X)
        originales = (f, primera, diff(primera, X))
        simples = self.intentar(_derivadas, f)
        if simples is None:
            return originales
        xs = muestrear(inferior, superior, 200)
        return tuple(  # type: ignore[return-value]
            s if _coinciden(s, o, xs) else o for s, o in zip(simples, originales)
        )

    def ceros(self, g: Expr, inferior: Valor, superior: Valor, tangentes: bool = False) -> Ceros:
        """Ceros de g en el intervalo abierto. `tangentes`: también donde no cambia de signo."""
        if not g.has(X):
            return Ceros((), True)
        a, b = inferior.aproximado, superior.aproximado
        numericos = _ceros_numericos(g, muestrear(a, b), tangentes)
        if inferior.es_exacto and superior.es_exacto:
            soluciones = self.intentar(_resolver, g, inferior.exacto, superior.exacto)
            if soluciones is not None:
                exactos = ordenar([
                    v for v in map(valor_exacto, soluciones)
                    if a < v.aproximado < b and not mismo(v, inferior) and not mismo(v, superior)
                ])
                if all(any(mismo(n, e) for e in exactos) for n in numericos):
                    return Ceros(exactos, True)
        return Ceros(numericos, False)

    def valor(self, f: Expr, x: Valor) -> Valor | None:
        """f(x), o None si no está definida."""
        preciso = evaluar_preciso(f, x)
        if not math.isfinite(preciso):
            return None
        if x.exacto is not None:
            exacto = self.intentar(_evaluar, f, x.exacto)
            if exacto is not None and mismo(exacto, valor_aproximado(preciso)):
                return exacto
        return CERO if abs(preciso) < 1e-9 else valor_aproximado(preciso)

    def limite(self, f: Expr, x: Valor, lado: int) -> Valor | None:
        """Límite lateral (en ±∞, `lado` no importa), o None si no existe o no se sabe."""
        numerico = limite_numerico(f, x, lado)
        if x.exacto is not None:
            hallado = self.intentar(_limite, f, x.exacto, lado)
            if hallado == _OSCILA and (numerico is None or math.isnan(numerico)):
                return None
            if isinstance(hallado, Valor) and _concuerdan(hallado, numerico):
                return hallado
        if numerico is None or math.isnan(numerico):
            return None
        return valor_aproximado(numerico)

    def periodo(self, f: Expr) -> Valor | None:
        """Periodo de f, sin comprobar su dominio. Solo exacto."""
        hallado = self.intentar(_periodo, f)
        if hallado is None or not repite(f, hallado.aproximado):
            return None
        return hallado

    def es_cero(self, expresion: Expr) -> bool:
        """Si se demuestra que la expresión vale siempre 0."""
        return bool(self.intentar(_es_cero, expresion))


def repite(f: Expr, periodo: float) -> bool:
    """Comprobación numérica de que f(x + periodo) = f(x)."""
    g, xs = funcion_numerica(f), np.linspace(-7.3, 8.9, 301)
    return bool(np.allclose(g(xs), g(xs + periodo), rtol=1e-5, atol=1e-5, equal_nan=True))


def ordenar(valores: Iterable[Valor]) -> tuple[Valor, ...]:
    """De menor a mayor y sin repetidos; entre dos iguales queda el exacto."""
    distintos: list[Valor] = []
    for v in sorted(valores, key=lambda v: v.aproximado):
        if not distintos or not mismo(distintos[-1], v):
            distintos.append(v)
        elif v.es_exacto and not distintos[-1].es_exacto:
            distintos[-1] = v
    return tuple(distintos)


def _coinciden(una: Expr, otra: Expr, xs: np.ndarray) -> bool:
    """Si dos expresiones dan lo mismo donde las dos se pueden calcular."""
    a, b = funcion_numerica(una)(xs), funcion_numerica(otra)(xs)
    validos = np.isfinite(a) & np.isfinite(b)
    if np.isfinite(b).any() and not validos.any():
        return False
    iguales = np.isclose(a[validos], b[validos], rtol=1e-5, atol=1e-6)
    return bool(iguales.mean() > 0.9) if iguales.size else True


def _concuerdan(simbolico: Valor, numerico: float | None) -> bool:
    """Un resultado de sympy se descarta si el límite numérico es claro y distinto."""
    if numerico is None:
        return True
    if math.isnan(numerico):
        return False
    if simbolico.es_infinito or math.isinf(numerico):
        return simbolico.aproximado == numerico
    return math.isclose(simbolico.aproximado, numerico, rel_tol=1e-4, abs_tol=1e-4)


def _ceros_numericos(g: Expr, xs: np.ndarray, tangentes: bool) -> tuple[Valor, ...]:
    f = funcion_numerica(g)

    def precisa(x: float) -> float:
        return evaluar_preciso(g, Valor(x))

    ceros = list(ceros_por_signo(f, xs, precisa))
    if tangentes:
        llanos = ceros_por_signo(funcion_numerica(diff(g, X)), xs)
        ceros += list(llanos[np.abs(f(llanos)) < 1e-9])
    return ordenar([valor_aproximado(float(c)) for c in ceros])


# Operaciones que se ejecutan en el proceso auxiliar.

def _derivadas(f: Expr) -> tuple[Expr, Expr, Expr]:
    f = simplify(f)
    primera = simplify(diff(f, X))
    return f, primera, simplify(diff(primera, X))


def _resolver(g: Expr, inferior: Expr, superior: Expr) -> list[Expr]:
    """Todos los ceros, o un error si sympy no los puede dar como una lista."""
    g = g.replace(tan, lambda angulo: sin(angulo) / cos(angulo))
    numerador = fraction(together(g))[0]
    if not numerador.has(X):
        return []
    try:
        return list(dict.fromkeys(real_roots(Poly(numerador, X))))
    except (PolynomialError, NotImplementedError):
        pass
    soluciones = solveset(g, X, Interval.open(inferior, superior))
    if soluciones is EmptySet:
        return []
    if not isinstance(soluciones, FiniteSet):
        raise NotImplementedError(M_("Sin lista de soluciones"))
    return list(soluciones)


def _evaluar(f: Expr, x: Expr) -> Valor:
    return valor_exacto(simplify(f.subs(X, x)))


def _limite(f: Expr, x: Expr, lado: int) -> Valor | str:
    hallado = limit(f, X, x, "+-"[lado < 0])
    if hallado.has(AccumBounds):
        return _OSCILA
    return valor_exacto(hallado if hallado.is_infinite else simplify(hallado))


def _periodo(f: Expr) -> Valor | None:
    periodo = periodicity(f, X)
    return None if periodo is None or periodo == Integer(0) else valor_exacto(periodo)


def _es_cero(expresion: Expr) -> bool:
    return simplify(expresion) == 0
