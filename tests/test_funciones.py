"""Tipos de función, tramos y descripción con palabras."""

import pytest
from sympy import Abs, Integer, Rational, S, Symbol, cos, exp, log, oo, pi, sin, sqrt, tan
from sympy.calculus.util import continuous_domain

from imabraille.nucleo.funciones.descripcion import (
    describir_expresion, describir_funcion, describir_tramo,
)
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.modelo import ErrorFuncion, Funcion, Limite, Tramo
from imabraille.nucleo.funciones.tipos import TIPOS, ErrorParametro

x = Symbol("x", real=True)


@pytest.mark.parametrize("tipo, parametros, esperada", [
    ("lineal", {"m": "2", "n": "-1,5"}, 2 * x - Rational(3, 2)),
    ("cuadratica", {"a": "1", "b": "0", "c": "-4"}, x**2 - 4),
    ("polinomica", {"coeficientes": "0; -3; 0; 1"}, x**3 - 3 * x),
    ("racional", {"P": "1", "Q": "-1; 1"}, 1 / (x - 1)),
    ("exponencial", {"a": "3", "b": "2", "c": "1", "d": "1", "k": "-5"}, 3 * 2 ** (x + 1) - 5),
    ("exponencial", {}, exp(x)),
    ("logaritmica", {"b": "10", "d": "1"}, log(x + 1) / log(10)),
    ("logaritmica", {"a": "2", "b": "e"}, 2 * log(x)),
    ("trigonometrica", {"A": "2", "B": "pi", "D": "1"}, 2 * sin(pi * x) + 1),
    ("trigonometrica", {"f": "coseno", "C": "pi/2"}, cos(x + pi / 2, evaluate=False)),
    ("trigonometrica", {"f": "tangente"}, tan(x)),
    ("absoluto", {"a": "-1", "h": "2", "k": "3"}, 3 - Abs(x - 2)),
    ("raiz", {"h": "-1", "k": "1"}, sqrt(x + 1) + 1),
    ("libre", {"expresion": "x^2 + 1"}, x**2 + 1),
])
def test_tipos(tipo: str, parametros: dict[str, str], esperada: object) -> None:
    assert TIPOS[tipo].construir(parametros) == esperada


@pytest.mark.parametrize("tipo", TIPOS)
def test_los_valores_por_defecto_son_validos(tipo: str) -> None:
    assert TIPOS[tipo].construir({}).has(x)


def test_racional_conserva_el_punto_evitable() -> None:
    expresion = TIPOS["racional"].construir({"P": "0; 0; 1", "Q": "0; 1"})
    assert 0 not in continuous_domain(expresion, x, S.Reals)


@pytest.mark.parametrize("tipo, parametros, afectado, mensaje", [
    ("lineal", {"m": "dos"}, "m",
     "Pendiente m: No se reconoce el nombre «dos» en el carácter 1"),
    ("cuadratica", {"a": "0"}, "a", "El parámetro a debe ser distinto de 0"),
    ("polinomica", {"coeficientes": "3; 0"}, "coeficientes",
     "El grado del polinomio debe ser de 1 a 6"),
    ("polinomica", {"coeficientes": "1;1;1;1;1;1;1;1"}, "coeficientes",
     "El grado del polinomio debe ser de 1 a 6"),
    ("racional", {"P": "0;0;0;0;0;1"}, "P", "El grado del numerador debe ser 4 como máximo"),
    ("racional", {"Q": "0; 0"}, "Q",
     "El denominador no puede ser 0 y su grado debe ser 4 como máximo"),
    ("exponencial", {"b": "1"}, "b", "La base b debe ser positiva y distinta de 1"),
    ("exponencial", {"b": "-2"}, "b", "La base b debe ser positiva y distinta de 1"),
    ("exponencial", {"b": "2", "c": "0", "d": "99999"}, "d",
     "Término d: Potencia demasiado grande"),
    ("logaritmica", {"b": "0"}, "b", "La base b debe ser positiva y distinta de 1"),
    ("logaritmica", {"c": "0", "d": "-1"}, "d",
     "Si c es 0, d debe ser positivo: el logaritmo no existiría"),
    ("trigonometrica", {"B": "0"}, "B", "El parámetro B debe ser distinto de 0"),
    ("trigonometrica", {"f": "secante"}, "f",
     "La función f debe ser seno, coseno o tangente"),
    ("absoluto", {"h": ""}, "h", "Desplazamiento horizontal h: Falta escribir un valor"),
    ("raiz", {"n": "1"}, "n", "El índice n debe ser un número entero mayor o igual que 2"),
    ("raiz", {"n": "5/2"}, "n", "El índice n debe ser un número entero mayor o igual que 2"),
    ("libre", {"expresion": "(x"}, "expresion",
     "Expresión: Paréntesis sin cerrar en el carácter 1"),
    ("lineal", {"z": "1"}, "z", "Lineal no tiene el parámetro z"),
])
def test_parametros_no_validos(
    tipo: str, parametros: dict[str, str], afectado: str, mensaje: str
) -> None:
    with pytest.raises(ErrorParametro) as error:
        TIPOS[tipo].construir(parametros)
    assert (error.value.parametro, str(error.value)) == (afectado, mensaje)


def test_coeficiente_no_valido_dice_cual() -> None:
    with pytest.raises(ErrorParametro, match="Coeficiente 2: Símbolo no permitido"):
        TIPOS["polinomica"].construir({"coeficientes": "1; ?; 3"})


def _tramo(desde: object, hasta: object, incluidos: str = "") -> Tramo:
    """Tramo con los límites incluidos que digan los corchetes de `incluidos`."""
    return Tramo(x, Limite(S(desde), "[" in incluidos), Limite(S(hasta), "]" in incluidos))


def test_sin_limites_es_toda_la_recta() -> None:
    tramo, = Funcion((Tramo(x),)).tramos
    assert (tramo.inferior.valor, tramo.superior.valor) == (-oo, oo)
    assert not tramo.inferior.incluido and not tramo.superior.incluido


def test_los_tramos_se_ordenan_y_admiten_huecos_y_contacto() -> None:
    ultimo, primero, medio = _tramo(5, oo), _tramo(-oo, 0), _tramo(0, 3, "[]")
    assert Funcion((ultimo, primero, medio)).tramos == (primero, medio, ultimo)
    Funcion((_tramo(0, 1), _tramo(1, 2)))  # el punto común puede faltar en los dos


@pytest.mark.parametrize("tramos, mensaje", [
    ((), "La función necesita al menos un tramo"),
    ((_tramo(0, 1), _tramo(3, 2)), "Tramo 2: el límite inferior debe ser menor que el superior"),
    ((_tramo(1, 1, "[]"),), "Tramo 1: el límite inferior debe ser menor que el superior"),
    ((_tramo(0, 2), _tramo(1, 3)), "Los tramos 1 y 2 se solapan"),
    ((_tramo(5, 6), _tramo(0, oo), _tramo(-2, -1)), "Los tramos 1 y 2 se solapan"),
    ((_tramo(1, 2, "["), _tramo(0, 1, "]")),
     "Los tramos 1 y 2 incluyen los dos el mismo punto: exclúyelo en uno de ellos"),
    ((_tramo(0, sqrt(3 + 2 * sqrt(2)), "]"), _tramo(1 + sqrt(2), 5, "[")),
     "Los tramos 1 y 2 incluyen los dos el mismo punto: exclúyelo en uno de ellos"),
])
def test_tramos_no_validos(tramos: tuple[Tramo, ...], mensaje: str) -> None:
    with pytest.raises(ErrorFuncion) as error:
        Funcion(tramos)
    assert str(error.value) == mensaje


def test_limites_no_validos() -> None:
    with pytest.raises(ErrorFuncion, match="infinito no puede estar incluido"):
        Limite(oo, True)
    with pytest.raises(ErrorFuncion, match="número real"):
        Limite(sqrt(Integer(-1)))


@pytest.mark.parametrize("texto, esperado", [
    ("x^2 - 4", "x al cuadrado menos 4"),
    ("-x^3 + x/2", "menos x al cubo más x partido por 2"),
    ("3x^5", "3 por x elevado a 5"),
    ("-3/4", "menos 3 partido por 4"),
    ("raiz(x)", "raíz de x"),
    ("raiz(x; 3)", "raíz cúbica de x"),
    ("raiz(x; 3)^2", "abre paréntesis raíz cúbica de x cierra paréntesis al cuadrado"),
    ("raiz(x; 6)", "raíz de índice 6 de x"),
    ("1/raiz(x)", "1 partido por raíz de x"),
    ("abs(x)", "valor absoluto de x"),
    ("e^x", "e elevado a x"),
    ("(1/2)^x", "abre paréntesis 1 partido por 2 cierra paréntesis elevado a x"),
    ("sen(x)^2", "abre paréntesis seno de x cierra paréntesis al cuadrado"),
    ("sen(x^2)", "seno de abre paréntesis x al cuadrado cierra paréntesis"),
    ("3log(x; 2)", "3 por logaritmo en base 2 de x"),
    ("ln(x)", "logaritmo neperiano de x"),
    ("1/(2x)", "1 partido por abre paréntesis 2 por x cierra paréntesis"),
    ("1/(1/x)", "1 partido por abre paréntesis 1 partido por x cierra paréntesis"),
    ("(x+1)/(x-1)", "abre paréntesis x más 1 cierra paréntesis partido por "
                    "abre paréntesis x menos 1 cierra paréntesis"),
    ("pi x", "pi por x"),
    ("0", "0"),
])
def test_describir_expresion(texto: str, esperado: str) -> None:
    assert describir_expresion(interpretar(texto)) == esperado


def test_describir_tramos() -> None:
    cuadrado = Tramo(interpretar("x^2-4"), superior=Limite(Integer(0)))
    assert describir_tramo(cuadrado) == (
        "f de x igual a x al cuadrado menos 4, para x menor que 0"
    )
    recta = Tramo(x, Limite(Integer(0), True), Limite(Rational(7, 2)))
    assert describir_funcion(Funcion((recta, cuadrado), "g")) == (
        "g de x igual a x al cuadrado menos 4, para x menor que 0\n"
        "g de x igual a x, para x mayor o igual que 0 y menor que 7 partido por 2"
    )
    assert describir_funcion(Funcion((Tramo(x),))) == "f de x igual a x"
