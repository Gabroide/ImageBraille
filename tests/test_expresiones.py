"""Expresiones escritas por el usuario: lectura, errores con posición y seguridad."""

import pytest
from sympy import E, Integer, Rational, S, Symbol, cos, exp, log, pi, sin, sqrt, tan
from sympy.calculus.util import continuous_domain

from imabraille.nucleo.funciones import expresiones
from imabraille.nucleo.funciones.expresiones import interpretar, leer_numero
from imabraille.nucleo.funciones.operaciones import ErrorExpresion

x = Symbol("x", real=True)


@pytest.mark.parametrize("texto, esperada", [
    ("2x", 2 * x),
    ("3(x+1)", 3 * x + 3),
    ("(x+1)(x-1)", (x + 1) * (x - 1)),
    ("2x sen(x)", 2 * x * sin(x)),
    ("x(x+1)", x * (x + 1)),
    ("0,5x + 1.25", x / 2 + Rational(5, 4)),
    ("-x^2", -(x**2)),
    ("x^-2", x**-2),
    ("2/-x", -2 / x),
    ("2^3^2", Integer(512)),
    ("1/2x", x / 2),
    ("2pi x", 2 * pi * x),
    ("e^(-x)", exp(-x)),
    ("SEN(x) + sin(x)", 2 * sin(x)),
    ("cos(x) - tan(2x)", cos(x) - tan(2 * x)),
    ("ln(x)", log(x)),
    ("log(x; 2)", log(x) / log(2)),
    ("log(8; 2)", Integer(3)),
    ("raiz(x)", sqrt(x)),
    ("raiz(x; 4)", x ** Rational(1, 4)),
    ("exp(x)", exp(x)),
    ("abs(-3)", Integer(3)),
])
def test_interpretar(texto: str, esperada: object) -> None:
    assert interpretar(texto) == esperada


def test_raiz_de_indice_impar_admite_negativos() -> None:
    raiz = interpretar("raiz(x; 3)")
    assert [raiz.subs(x, v) for v in (-8, 0, 8)] == [-2, 0, 2]
    assert interpretar("raiz(-8; 3)") == -2


@pytest.mark.parametrize("texto, fuera", [
    ("x/x", 0), ("x^2/x", 0), ("(x^2-1)/(x-1)", 1), ("1/(1/x)", 0), ("ln(x) - ln(x)", -1),
    ("raiz(x)^2", -1), ("0/x", 0), ("5 + 2*x/x", 0),
])
def test_no_se_pierde_el_dominio(texto: str, fuera: int) -> None:
    dominio = continuous_domain(interpretar(texto), x, S.Reals)
    assert fuera not in dominio
    assert 3 in dominio


@pytest.mark.parametrize("texto, mensaje", [
    ("sen(2x) + 3(x+1", "Paréntesis sin cerrar en el carácter 12"),
    ("x)", "Paréntesis cerrado sin abrir en el carácter 2"),
    ("x + * 3", "Falta un valor antes de «*» en el carácter 5"),
    ("x +", "Falta un valor después de «+» en el carácter 3"),
    ("x2", "Falta un operador antes de «2» en el carácter 2"),
    ("x**2", "Falta un valor antes de «*» en el carácter 3"),
    ("()", "Falta un valor antes de «)» en el carácter 2"),
    ("sen x", "Falta un paréntesis después de «sen» en el carácter 5"),
    ("1 + seno(x)", "No se reconoce el nombre «seno» en el carácter 5"),
    ("(x; 2)", "Punto y coma fuera de una función en el carácter 3"),
    ("log(x)", "Faltan valores en «log», por ejemplo log(x; 10) en el carácter 1"),
    ("sen(x; 2)", "Sobran valores en «sen» en el carácter 1"),
    ("raiz(x; 2,5)", "El índice de la raíz debe ser un número entero mayor o igual que 2"
                     " en el carácter 1"),
    ("log(x; 1)", "La base del logaritmo debe ser un número positivo y distinto de 1"
                  " en el carácter 1"),
    ("1/0", "Hay una división entre cero o un logaritmo de cero"),
    ("raiz(-1)", "El resultado no es un número real en el carácter 1"),
    ("(-2)^x", "La base de una potencia con x en el exponente debe ser positiva"),
    ("  ", "Falta escribir un valor"),
])
def test_errores(texto: str, mensaje: str) -> None:
    with pytest.raises(ErrorExpresion) as error:
        interpretar(texto)
    assert str(error.value) == mensaje


@pytest.mark.parametrize("texto", [
    "__import__('os')", "__import__", "lambda", "lambda x: x", "x.real", "x.__class__", "x_1",
    "eval(x)", "n1", "f1(x)", "x[0]", "'a'", "x=1", "x,x", "x;__import__", "1if x else 2",
    "x" * (expresiones.MAX_CARACTERES + 1),
])
def test_lo_peligroso_no_llega_a_sympy(texto: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def prohibido(*args: object, **kwargs: object) -> None:
        pytest.fail("El texto ha llegado a sympy")

    monkeypatch.setattr(expresiones, "parse_expr", prohibido)
    with pytest.raises(ErrorExpresion):
        interpretar(texto)


@pytest.mark.parametrize("texto", ["9^9^9^9", "raiz(2)^(10^10)", "(2x)^(10^10)", "2^-99999"])
def test_potencias_enormes_se_rechazan_sin_calcularlas(texto: str) -> None:
    with pytest.raises(ErrorExpresion, match="demasiado grande"):
        interpretar(texto)


@pytest.mark.parametrize("texto, esperado", [
    ("-2", Integer(-2)), ("1,5", Rational(3, 2)), ("0.1", Rational(1, 10)),
    ("3/4", Rational(3, 4)), ("pi/2", pi / 2), ("e", E), ("raiz(2)", sqrt(2)),
])
def test_leer_numero(texto: str, esperado: object) -> None:
    assert leer_numero(texto) == esperado


def test_un_numero_no_admite_la_variable() -> None:
    with pytest.raises(ErrorExpresion, match="sin la variable x en el carácter 2"):
        leer_numero("2x")
