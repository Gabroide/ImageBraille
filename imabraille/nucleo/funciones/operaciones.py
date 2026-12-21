"""Operaciones entre expresiones sympy que no pierden dominio ni dan resultados no reales.

sympy simplifica por su cuenta `x/x` a `1`, aunque en 0 no esté definida. Aquí, si al operar
desaparece una restricción del dominio, la operación se deja sin evaluar.
"""

from collections.abc import Callable

from sympy import Abs, Add, E, Expr, I, Integer, Mul, Piecewise, Pow, Rational, Symbol
from sympy import cos, log, nan, oo, sin, tan, zoo

from imabraille.i18n import M_

X = Symbol("x", real=True)
MAX_BITS_POTENCIA = 4096


class ErrorExpresion(ValueError):
    """Expresión no válida. `posicion` es el carácter (desde 1) donde está el error, si se sabe."""

    def __init__(self, mensaje: str, posicion: int | None = None) -> None:
        super().__init__(mensaje if posicion is None else M_(
            "{mensaje} en el carácter {posicion}", mensaje=mensaje, posicion=posicion))
        self.mensaje = mensaje
        self.posicion = posicion


def sumar(*terminos: Expr) -> Expr:
    """Suma de los términos."""
    return _operar(Add, terminos)


def multiplicar(*factores: Expr) -> Expr:
    """Producto de los factores."""
    return _operar(Mul, factores)


def dividir(numerador: Expr, denominador: Expr) -> Expr:
    """Cociente que conserva los puntos donde se anula el denominador."""
    return multiplicar(numerador, elevar(denominador, Integer(-1)))


def elevar(base: Expr, exponente: Expr) -> Expr:
    """Potencia. Rechaza las que darían un número enorme o una base negativa con exponente x."""
    if exponente.is_Rational:
        numeros = base.atoms(Rational)
        bits = max((max(abs(n.p), n.q).bit_length() for n in numeros), default=1)
        if bits * abs(exponente) > MAX_BITS_POTENCIA:
            raise ErrorExpresion(M_("Potencia demasiado grande"))
    if exponente.has(X) and not base.has(X) and not base.is_positive:
        raise ErrorExpresion(M_("La base de una potencia con x en el exponente debe ser positiva"))
    if isinstance(base, Piecewise):  # raíz de índice impar: sympy elevaría cada caso aparte
        return Pow(base, exponente, evaluate=False)
    return _operar(Pow, (base, exponente))


def raiz(radicando: Expr, indice: Expr) -> Expr:
    """Raíz real. Con índice impar también está definida para radicandos negativos."""
    if not (indice.is_Integer and indice >= 2):
        raise ErrorExpresion(M_(
            "El índice de la raíz debe ser un número entero mayor o igual que 2"))
    exponente = Rational(1, indice)
    if indice % 2 == 0:
        return elevar(radicando, exponente)
    opuesto = multiplicar(Integer(-1), radicando)
    if not radicando.has(X):
        if radicando.is_negative:
            return multiplicar(Integer(-1), elevar(opuesto, exponente))
        return elevar(radicando, exponente)
    negativa = multiplicar(Integer(-1), elevar(opuesto, exponente))
    return Piecewise(
        (negativa, radicando < 0), (elevar(radicando, exponente), True), evaluate=False
    )


def logaritmo(argumento: Expr, base: Expr = E) -> Expr:
    """Logaritmo en una base constante, positiva y distinta de 1."""
    if base.has(X) or not base.is_positive or base == 1:
        raise ErrorExpresion(M_(
            "La base del logaritmo debe ser un número positivo y distinto de 1"))
    if not argumento.has(X):
        return _comprobar(log(argumento, base))
    neperiano = _aplicar(log, argumento)
    return neperiano if base == E else dividir(neperiano, _aplicar(log, base))


def seno(argumento: Expr) -> Expr:
    """Seno, en radianes."""
    return _aplicar(sin, argumento)


def coseno(argumento: Expr) -> Expr:
    """Coseno, en radianes."""
    return _aplicar(cos, argumento)


def tangente(argumento: Expr) -> Expr:
    """Tangente, en radianes."""
    return _aplicar(tan, argumento)


def valor_absoluto(argumento: Expr) -> Expr:
    """Valor absoluto."""
    return _aplicar(Abs, argumento)


def _aplicar(funcion: Callable[..., Expr], argumento: Expr) -> Expr:
    """Función de un argumento. Con x no se simplifica, para conservar lo que se escribió."""
    if argumento.has(X):
        return funcion(argumento, evaluate=False)
    return _comprobar(funcion(argumento))


def _operar(operacion: Callable[..., Expr], argumentos: tuple[Expr, ...]) -> Expr:
    """Resultado evaluado, o sin evaluar si al evaluarlo se pierde alguna restricción."""
    resultado = _comprobar(operacion(*argumentos))
    antes = set().union(*(_restricciones(a) for a in argumentos))
    if antes - _restricciones(resultado):
        return operacion(*argumentos, evaluate=False)
    return resultado


def _comprobar(expresion: Expr) -> Expr:
    """Rechaza infinitos, indeterminaciones y números complejos."""
    if expresion.has(zoo, nan, oo, -oo):
        raise ErrorExpresion(M_("Hay una división entre cero o un logaritmo de cero"))
    if expresion.has(I) or (not expresion.has(X) and expresion.is_real is False):
        raise ErrorExpresion(M_("El resultado no es un número real"))
    return expresion


def _restricciones(expresion: Expr) -> set[tuple[str, Expr]]:
    """Condiciones que limitan el dominio: denominadores, raíces, logaritmos y tangentes."""
    condiciones: set[tuple[str, Expr]] = set()
    for potencia in expresion.atoms(Pow):
        base, exponente = potencia.args
        if not base.has(X) or base.is_positive:
            continue
        if not exponente.is_integer and not base.is_nonnegative:
            condiciones.add(("raíz", base))
        if not exponente.is_nonnegative:
            condiciones.add(("denominador", base))
    for funcion in expresion.atoms(log, tan):
        argumento = funcion.args[0]
        if argumento.has(X) and not (isinstance(funcion, log) and argumento.is_positive):
            condiciones.add((funcion.func.__name__, argumento))
    return condiciones
