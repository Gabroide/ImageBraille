"""Métodos numéricos del estudio: muestreo, cambios de signo, bisección y límites laterales."""

import math
from collections.abc import Callable
from functools import lru_cache

import mpmath
import numpy as np
from sympy import Expr, Float, Integer, lambdify

from .numeros import Valor
from .operaciones import X

Funcion1D = Callable[[np.ndarray], np.ndarray]

RADIO = 1000.0  # parte de un intervalo infinito que se estudia
MUESTRAS = 8000
RUIDO = 1e-13  # por debajo, el signo no es fiable
CIFRAS = 60
MAX_COMPROBADOS = 4000  # con más ceros, el estudio se recorta y se vuelven a buscar
_PASOS_BISECCION = 100


@lru_cache(maxsize=256)  # compilar una fórmula larga cuesta más que evaluarla
def funcion_numerica(expresion: Expr) -> Funcion1D:
    """Función sobre vectores; NaN donde no está definida. No comprueba el dominio."""
    grandes = {n: Float(n) for n in expresion.atoms(Integer) if abs(n) > 2**53}
    calcular = lambdify(X, expresion.xreplace(grandes) if grandes else expresion, "numpy", cse=True)

    def evaluar(xs: np.ndarray) -> np.ndarray:
        xs = np.asarray(xs, dtype=float)
        with np.errstate(all="ignore"):
            try:
                return np.broadcast_to(np.asarray(calcular(xs), dtype=float), xs.shape)
            except (OverflowError, ZeroDivisionError, TypeError):
                return np.full(xs.shape, np.nan)

    return evaluar


def muestrear(inferior: float, superior: float, cuantas: int = MUESTRAS) -> np.ndarray:
    """Puntos interiores en orden, más juntos cerca de los extremos y, si cabe, del 0.

    Un extremo infinito se sustituye por `RADIO`, o por el otro extremo más `RADIO`.
    """
    a = min(-RADIO, superior - RADIO) if math.isinf(inferior) else inferior
    b = max(RADIO, inferior + RADIO) if math.isinf(superior) else superior
    cerca = (b - a) * np.geomspace(1e-9, 0.5, cuantas // 4)
    centro = np.geomspace(1e-4, RADIO, cuantas // 2)
    xs = np.concatenate([np.linspace(a, b, cuantas), a + cerca, b - cerca, centro, -centro])
    return np.unique(xs[(xs > a) & (xs < b)])


def ceros_por_signo(
    f: Funcion1D, xs: np.ndarray, precisa: Callable[[float], float] | None = None
) -> np.ndarray:
    """Ceros de f entre muestras seguidas con distinto signo. Descarta los saltos a ±∞.

    Con `precisa` (f con muchas cifras) se descartan los cambios debidos al redondeo, que
    aparecen junto a los polos.
    """
    ys = f(xs)
    signos = np.where(np.abs(ys) <= RUIDO, 0.0, np.sign(ys))
    utiles = np.flatnonzero(signos != 0)  # incluye los NaN, que separan zonas
    izquierda, derecha = utiles[:-1], utiles[1:]
    cambia = (signos[izquierda] * signos[derecha] < 0) & (derecha - izquierda <= 3)
    izquierda, derecha = izquierda[cambia], derecha[cambia]
    ceros = biseccion(f, xs[izquierda], xs[derecha])
    cota = np.maximum(np.abs(ys[izquierda]), np.abs(ys[derecha]))
    validos = np.abs(f(ceros)) <= cota
    if precisa is not None and validos.sum() <= MAX_COMPROBADOS:
        for i in np.flatnonzero(validos):
            validos[i] = precisa(xs[izquierda[i]]) * precisa(xs[derecha[i]]) <= 0
    return ceros[validos]


def biseccion(f: Funcion1D, inferior: np.ndarray, superior: np.ndarray) -> np.ndarray:
    """Cero de f en cada intervalo, con la precisión de la coma flotante."""
    a, b = np.array(inferior, dtype=float), np.array(superior, dtype=float)
    signo = np.sign(f(a))
    for _ in range(_PASOS_BISECCION):
        medio = (a + b) / 2
        igual = np.sign(f(medio)) == signo
        a, b = np.where(igual, medio, a), np.where(igual, b, medio)
    return (a + b) / 2


def evaluar_preciso(expresion: Expr, x: Valor) -> float:
    """Valor en un punto, con muchas cifras. NaN si no está definida o no es real."""
    with mpmath.workdps(CIFRAS):
        # El margen admite una raíz par cuyo radicando es un cero aproximado.
        return float(_preciso(_funcion_precisa(expresion), _punto(x), mpmath.mpf(10) ** -6))


@lru_cache(maxsize=256)
def _funcion_precisa(expresion: Expr) -> Callable[..., object]:
    return lambdify(X, expresion, "mpmath", cse=True)


def _punto(x: Valor) -> mpmath.mpf:
    if x.exacto is None:
        return mpmath.mpf(x.aproximado)
    return mpmath.mpf(str(x.exacto.evalf(CIFRAS)))


def _preciso(
    f: Callable[..., object], x: mpmath.mpf, margen: mpmath.mpf = mpmath.mpf(10) ** -40
) -> mpmath.mpf:
    try:
        y = mpmath.mpmathify(f(x))
    except (ArithmeticError, ValueError, TypeError):
        return mpmath.nan
    if isinstance(y, mpmath.mpc):
        return y.real if abs(y.imag) <= margen * max(1, abs(y.real)) else mpmath.nan
    return y


def limite_numerico(expresion: Expr, x: Valor, lado: int) -> float | None:
    """Límite en x por la izquierda (lado −1) o la derecha (1); en ±∞, `lado` no importa.

    NaN si oscila y None si no se puede decidir.
    """
    f = _funcion_precisa(expresion)
    valores: list[mpmath.mpf] = []
    with mpmath.workdps(CIFRAS):
        base = mpmath.mpf(0) if x.es_infinito else _punto(x)
        # Un punto aproximado tiene su propio error: no sirve acercarse más.
        pasos = 25 if x.es_exacto or x.es_infinito else 7
        for k in range(1, pasos + 1):
            irregular = 1 + mpmath.mpf(k * 0.618 % 1) / 8  # para no caer siempre en ceros
            if x.es_infinito:
                punto = math.copysign(1, x.aproximado) * mpmath.mpf(10) ** k * irregular
            else:
                punto = base + lado * max(1, abs(base)) * mpmath.mpf(10) ** -k * irregular
            y = _preciso(f, punto)
            if mpmath.isnan(y):
                continue
            valores.append(y)
            if abs(y) > mpmath.mpf(10) ** 250:
                return math.inf if y > 0 else -math.inf
            ultimos = valores[-4:]
            if len(ultimos) == 4 and max(ultimos) - min(ultimos) <= 1e-14 * (1 + abs(y)):
                return float(y)
        tendencia = _tendencia(valores)
        if tendencia is not None or x.es_infinito:
            return tendencia
        return _extrapolar(
            [_preciso(f, base + lado * mpmath.mpf(10) ** -k) for k in range(3, 8)]
        )


def _tendencia(valores: list[mpmath.mpf]) -> float | None:
    """Hacia dónde va la sucesión: un número, ±∞, NaN si oscila o None si no está claro."""
    if len(valores) < 6:
        return None
    ultimo, mitad = valores[-1], valores[len(valores) // 2]
    saltos = [b - a for a, b in zip(valores, valores[1:])]
    if max(map(abs, saltos[-2:])) < 1e-6 * (1 + abs(ultimo)):
        return float(ultimo)
    crece = all(s > 0 for s in saltos[-5:]) or all(s < 0 for s in saltos[-5:])
    if crece and saltos[-1] * ultimo > 0:
        if abs(ultimo - mitad) >= 0.8 * abs(mitad - valores[0]):
            return math.inf if ultimo > 0 else -math.inf
        return None
    return None if crece or abs(saltos[-1]) < 1e-3 * (1 + abs(ultimo)) else math.nan


def _extrapolar(valores: list[mpmath.mpf]) -> float | None:
    """Límite de una convergencia lenta, como la de una raíz (método de Aitken)."""
    if any(mpmath.isnan(v) for v in valores):
        return None
    estimados = []
    for a, b, c in zip(valores, valores[1:], valores[2:]):
        if abs(c - b) >= abs(b - a):
            return None
        estimados.append(c - (c - b) ** 2 / ((c - b) - (b - a)))
    final = estimados[-1]
    if abs(final - estimados[-2]) >= 1e-4 * (1 + abs(final)):
        return None
    return 0.0 if abs(final) < 1e-5 else float(f"{float(final):.5g}")


def cotas_cerca(f: Funcion1D, x: float, lado: int) -> tuple[float, float] | None:
    """Menor y mayor valor de f al acercarse a x, aproximados; ±∞ si la oscilación crece."""
    pasos = np.geomspace(1.0, 10.0, MUESTRAS)
    if math.isinf(x):
        cerca, lejos = math.copysign(1, x) * 1e2 * pasos, math.copysign(1, x) * 1e5 * pasos
    else:
        cerca, lejos = x + lado * 1e-3 * pasos, x + lado * 1e-6 * pasos
    antes, despues = (y[np.isfinite(y)] for y in (f(cerca), f(lejos)))
    if not antes.size or not despues.size:
        return None
    menor, mayor = min(antes.min(), despues.min()), max(antes.max(), despues.max())
    if despues.max() > 1.2 * max(antes.max(), 1e-6):
        mayor = math.inf
    if despues.min() < 1.2 * min(antes.min(), -1e-6):
        menor = -math.inf
    return float(menor), float(mayor)
