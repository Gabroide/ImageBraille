"""Condiciones del dominio y puntos angulosos de una expresión, y sus ramas sin valor absoluto."""

from dataclasses import dataclass
from enum import Enum, auto

import numpy as np
from sympy import Abs, Expr, Piecewise, cos, log, tan, true
from sympy.core.relational import Relational

from .numerico import evaluar_preciso, funcion_numerica
from .numeros import Valor
from .operaciones import X


class Exigencia(Enum):
    NO_NULA = auto()
    POSITIVA = auto()
    NO_NEGATIVA = auto()


@dataclass(frozen=True)
class Condicion:
    """Lo que debe cumplir `expresion` para que la función esté definida."""

    expresion: Expr
    exigencia: Exigencia

    def cumple(self, valores: np.ndarray) -> np.ndarray:
        """Para cada valor de la expresión, si cumple la condición."""
        if self.exigencia is Exigencia.NO_NULA:
            return valores != 0
        return valores > 0 if self.exigencia is Exigencia.POSITIVA else valores >= 0

    def cumple_en(self, x: Valor) -> bool:
        """Si se cumple en un punto, que puede ser un cero aproximado de la expresión."""
        valor = evaluar_preciso(self.expresion, x)
        if abs(valor) < 1e-9:
            return self.exigencia is Exigencia.NO_NEGATIVA
        return bool(self.cumple(np.array(valor)))

    def cumple_entre(self, xs: np.ndarray) -> bool:
        """Si se cumple en un intervalo sin ceros, del que se dan unas muestras."""
        valores = funcion_numerica(self.expresion)(xs)
        validos = valores[~np.isnan(valores)]
        return bool(validos.size and self.cumple(validos).mean() > 0.5)

    @property
    def periodica(self) -> Expr:
        """Expresión que se repite si lo hace la condición: un denominador puede cambiar de
        signo en cada periodo, como el de la tangente."""
        return self.expresion**2 if self.exigencia is Exigencia.NO_NULA else self.expresion


def restricciones(expresion: Expr) -> tuple[list[Condicion], list[Expr]]:
    """Condiciones del dominio y expresiones en cuyos ceros puede haber un punto anguloso."""
    condiciones: dict[Condicion, None] = {}
    angulosos: dict[Expr, None] = {}
    _recorrer(expresion, condiciones, angulosos)
    return list(condiciones), list(angulosos)


def _recorrer(e: Expr, condiciones: dict[Condicion, None], angulosos: dict[Expr, None]) -> None:
    if not e.has(X):
        return
    if isinstance(e, Piecewise):  # raíz de índice impar: existe para cualquier radicando
        angulosos[_radicando(e)] = None
        _recorrer(_radicando(e), condiciones, angulosos)
        return
    if e.is_Pow:
        exigencia = _exigencia(e.base, e.exp)
        if exigencia is not None:
            condiciones[Condicion(_radicando(e.base), exigencia)] = None
    elif isinstance(e, log):
        condiciones[Condicion(_radicando(e.args[0]), Exigencia.POSITIVA)] = None
    elif isinstance(e, tan):
        condiciones[Condicion(cos(e.args[0]), Exigencia.NO_NULA)] = None
    elif isinstance(e, Abs):
        angulosos[_radicando(e.args[0])] = None
    for argumento in e.args:
        _recorrer(argumento, condiciones, angulosos)


def _exigencia(base: Expr, exponente: Expr) -> Exigencia | None:
    if not base.has(X):
        return None
    if exponente.has(X):
        return Exigencia.POSITIVA
    if exponente.is_Integer:
        return Exigencia.NO_NULA if exponente < 0 else None
    return Exigencia.POSITIVA if exponente.is_negative else Exigencia.NO_NEGATIVA


def _radicando(e: Expr) -> Expr:
    """De una raíz de índice impar, el radicando, que tiene su mismo signo; si no, `e`."""
    if not isinstance(e, Piecewise):
        return e
    condicion = e.args[0].cond  # radicando < 0, quizá escrito al revés
    if not isinstance(condicion, Relational):  # radicando de signo constante
        return next(caso.expr for caso in e.args if caso.cond == true)
    return -_diferencia(condicion)


def _diferencia(condicion: Relational) -> Expr:
    """Expresión que es positiva cuando se cumple la desigualdad."""
    diferencia = condicion.lhs - condicion.rhs
    return diferencia if ">" in condicion.rel_op else -diferencia


def rama(expresion: Expr, xs: np.ndarray) -> Expr:
    """La misma función sin valores absolutos ni casos, válida alrededor de `xs`."""
    if not expresion.has(Abs, Piecewise):
        return expresion
    if isinstance(expresion, Piecewise):
        for expr, condicion in expresion.args:
            if condicion == true or (
                isinstance(condicion, Relational) and _signo(_diferencia(condicion), xs) > 0
            ):
                return rama(expr, xs)
    if isinstance(expresion, Abs):
        interior = rama(expresion.args[0], xs)
        return -interior if _signo(interior, xs) < 0 else interior
    return expresion.func(*(rama(a, xs) for a in expresion.args))


def _signo(expresion: Expr, xs: np.ndarray) -> float:
    valores = np.sign(funcion_numerica(expresion)(xs))
    return float(np.nansum(valores))
