"""Escritura y comparación de números exactos y aproximados, y límites numéricos."""

import math

import pytest
from sympy import E, Integer, Rational, Symbol, atan, exp, log, oo, pi, sin, sqrt

from imabraille.nucleo.funciones.numerico import limite_numerico
from imabraille.nucleo.funciones.numeros import (
    CERO, INFINITO, escribir, mismo, valor_aproximado, valor_exacto,
)

x = Symbol("x", real=True)


@pytest.mark.parametrize("expresion, texto", [
    (Integer(-2), "-2"),
    (Rational(3, 4), "3/4 = 0,75"),
    (Rational(-1, 3), "-1/3 ≈ -0,333"),
    (sqrt(2), "√2 ≈ 1,414"),
    (pi / 2, "π/2 ≈ 1,571"),
    (2 * pi, "2π ≈ 6,283"),
    (E, "e ≈ 2,718"),
    (exp(2), "e^2 ≈ 7,389"),
    (log(2), "ln(2) ≈ 0,693"),
    (oo, "+∞"),
    (-oo, "-∞"),
    (atan(2), "≈ 1,107"),
    (Rational(123456, 654321), "≈ 0,189"),
])
def test_escribir_exactos(expresion: object, texto: str) -> None:
    assert escribir(valor_exacto(expresion)) == texto


@pytest.mark.parametrize("numero, texto", [
    (0.739085133, "≈ 0,739"), (-1e-15, "≈ 0"), (12.0, "≈ 12"), (0.00012345, "≈ 1,23·10^-4"),
    (math.inf, "+∞"),
])
def test_escribir_aproximados(numero: float, texto: str) -> None:
    assert escribir(valor_aproximado(numero)) == texto


def test_marca_de_exactitud() -> None:
    assert valor_exacto(sqrt(2)).es_exacto
    assert not valor_aproximado(1.4142).es_exacto
    assert mismo(valor_exacto(sqrt(2)), valor_aproximado(math.sqrt(2)))
    assert not mismo(valor_exacto(Integer(1)), valor_exacto(1 + Rational(1, 10**8)))
    with pytest.raises(ValueError):
        valor_exacto(sqrt(-1))


@pytest.mark.parametrize("expresion, punto, lado, esperado", [
    (sin(x) / x, CERO, 1, 1.0),
    (1 / x, CERO, -1, -math.inf),
    (log(x), CERO, 1, -math.inf),
    (exp(x), valor_exacto(-oo), 1, 0.0),
    (sqrt(x**2 + x) - x, INFINITO, 1, 0.5),
])
def test_limite_numerico(expresion: object, punto: object, lado: int, esperado: float) -> None:
    assert limite_numerico(expresion, punto, lado) == pytest.approx(esperado, abs=1e-6)


def test_limite_que_no_existe_o_no_se_decide() -> None:
    assert math.isnan(limite_numerico(sin(1 / x), CERO, 1))
    assert limite_numerico(1 / log(x), CERO, 1) is None  # converge demasiado despacio
