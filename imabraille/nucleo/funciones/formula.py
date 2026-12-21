"""Fórmulas con signos matemáticos, para la pantalla: «f(x) = x² - 4, si x < 0»."""

from sympy import Abs, E, Expr, Piecewise, cos, exp, log, pi, sin, tan

from imabraille.i18n import CASTELLANO, Contenido

from .descripcion import (
    describir_expresion, describir_funcion, describir_tramo, es_divisor, sacar_logaritmo,
    separar_producto,
)
from .modelo import Funcion, Tramo
from .operaciones import X
from .textos import Escritura

_FUNCIONES = {sin: "sen", cos: "cos", tan: "tan", log: "ln"}
_ATOMOS = {X: "x", pi: "π", E: "e"}
_ARRIBA = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_ABAJO = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def expresion_escrita(
    expresion: Expr, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """Expresión con palabras o con signos."""
    if escritura is Escritura.SIGNOS:
        return _escribir(expresion)
    return describir_expresion(expresion, idioma)


def tramo_escrito(
    tramo: Tramo, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """Fórmula del tramo y los valores de x en los que vale, con palabras o con signos."""
    if escritura is Escritura.SIGNOS:
        return _con_signos(tramo, "f", idioma)
    return describir_tramo(tramo, idioma=idioma)


def funcion_escrita(
    funcion: Funcion, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """Una línea por tramo, de izquierda a derecha."""
    if escritura is Escritura.SIGNOS:
        return "\n".join(_con_signos(t, funcion.nombre, idioma) for t in funcion.tramos)
    return describir_funcion(funcion, idioma)


def condicion_escrita(
    variable: str, inferior: str | None, incluye_inferior: bool, superior: str | None,
    incluye_superior: bool,
) -> str:
    """«x < 10», «x ≥ 2», «-3 ≤ x < 2» o «x ∈ ℝ». Un límite infinito es None."""
    if inferior is None and superior is None:
        return f"{variable} ∈ ℝ"
    if superior is None:
        return f"{variable} {'≥' if incluye_inferior else '>'} {inferior}"
    condicion = f"{variable} {'≤' if incluye_superior else '<'} {superior}"
    if inferior is None:
        return condicion
    return f"{inferior} {'≤' if incluye_inferior else '<'} {condicion}"


def _con_signos(tramo: Tramo, nombre: str, idioma: Contenido) -> str:
    formula = f"{nombre}(x) = {_escribir(tramo.expresion)}"
    limites = (tramo.inferior, tramo.superior)
    if all(limite.valor.is_infinite for limite in limites):
        return formula
    datos = [
        dato for limite in limites
        for dato in (None if limite.valor.is_infinite else _escribir(limite.valor), limite.incluido)
    ]
    return idioma.t("{formula}, si {condicion}").format(
        formula=formula, condicion=condicion_escrita("x", *datos))


def _escribir(expresion: Expr) -> str:
    if expresion.is_Integer and expresion >= 0:
        return str(expresion)
    if expresion.is_Add:
        return _suma(expresion)
    if expresion.is_Mul or expresion.is_Rational or es_divisor(expresion):
        return _producto(expresion)
    if isinstance(expresion, Piecewise):  # raíz de índice impar: el último caso es x ≥ 0
        return _escribir(expresion.args[-1].expr)
    if expresion.is_Pow:
        return _potencia(expresion.base, expresion.exp)
    if isinstance(expresion, exp):
        return _potencia(E, expresion.args[0])
    if expresion in _ATOMOS:
        return _ATOMOS[expresion]
    dentro = _escribir(expresion.args[0])
    return f"|{dentro}|" if isinstance(expresion, Abs) else f"{_FUNCIONES[expresion.func]}({dentro})"


def _suma(suma: Expr) -> str:
    """Términos en orden de grado."""
    frase = ""
    for termino in suma.as_ordered_terms():
        parte = _factor(termino) if termino.is_Add else _escribir(termino)
        if not frase:
            frase = parte
        else:
            frase += f" - {parte[1:]}" if parte.startswith("-") else f" + {parte}"
    return frase


def _producto(producto: Expr) -> str:
    """Signo, numerador y, tras una barra, el denominador."""
    negativo, arriba, abajo = separar_producto(producto)
    logaritmo = sacar_logaritmo(arriba, abajo)
    factores = [_factor(f) for f in arriba]
    if logaritmo is not None:
        de, base = logaritmo
        indice = str(base).translate(_ABAJO) if base.is_Integer else f"_{_agrupar(base)}"
        factores.append(f"log{indice}({_escribir(de)})")
    frase = ("-" if negativo else "") + (_unir(factores) or "1")
    if not abajo:
        return frase
    divisor = _unir([_factor(f) for f in abajo])
    return f"{frase}/({divisor})" if len(abajo) > 1 else f"{frase}/{divisor}"


def _unir(factores: list[str]) -> str:
    """Factores seguidos tras un número («2x») y, si no, con un punto («x·sen(x)»)."""
    frase = ""
    for factor in factores:
        # Un índice de raíz tras un número parecería su exponente.
        seguido = frase.isdecimal() and (factor[0].isalpha() or factor[0] in "(√|")
        frase += factor if not frase or seguido else f"·{factor}"
    return frase


def _potencia(base: Expr, exponente: Expr) -> str:
    if exponente.is_Rational and exponente.p == 1 and exponente.q > 1:
        indice = "" if exponente.q == 2 else str(exponente.q).translate(_ARRIBA)
        return f"{indice}√{_agrupar(base)}"
    if exponente.is_Integer and exponente >= 0:
        return _agrupar(base) + str(exponente).translate(_ARRIBA)
    return f"{_agrupar(base)}^{_agrupar(exponente)}"


def _factor(expresion: Expr) -> str:
    """Factor de un producto: con paréntesis las sumas, los productos y los cocientes."""
    frase = _escribir(expresion)
    compuesta = expresion.is_Add or expresion.is_Mul or es_divisor(expresion)
    return f"({frase})" if compuesta else frase


def _agrupar(expresion: Expr) -> str:
    """Con paréntesis, salvo que sea x, una constante o un entero no negativo."""
    frase = _escribir(expresion)
    simple = expresion in _ATOMOS or (expresion.is_Integer and expresion >= 0)
    return frase if simple else f"({frase})"
