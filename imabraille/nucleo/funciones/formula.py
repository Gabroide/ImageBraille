"""Fórmulas con signos matemáticos, para la pantalla, «f(x) = x² - 4, si x < 0», o en CMU."""

from sympy import Abs, E, Expr, Piecewise, cos, exp, log, pi, sin, tan

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.braille.matematicas import sympy_a_mathml
from imabraille.nucleo.braille.texto_matematico import Formula, incrustar

from .descripcion import (
    describir_condicion, describir_decimal, describir_expresion, describir_funcion,
    describir_tramo, describir_valor, es_divisor, sacar_logaritmo, separar_producto,
)
from .modelo import Funcion, Tramo
from .numeros import Valor, escribir, escribir_aproximado, escribir_exacto
from .operaciones import X
from .textos import Escritura, texto

_FUNCIONES = {sin: "sen", cos: "cos", tan: "tan", log: "ln"}
_RELACIONES = {
    "<": "<mo>&lt;</mo>", ">": "<mo>&gt;</mo>", "≤": "<mo>≤</mo>", "≥": "<mo>≥</mo>"}
_ATOMOS = {X: "x", pi: "π", E: "e"}
_ARRIBA = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_ABAJO = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def expresion_escrita(
    expresion: Expr, escritura: Escritura, idioma: Contenido = CASTELLANO
) -> str:
    """Expresión con palabras, con signos o en CMU."""
    if escritura is Escritura.SIGNOS:
        return _escribir(expresion)
    palabras = describir_expresion(expresion, idioma)
    if escritura is Escritura.CMU:
        return _incrustar(sympy_a_mathml(expresion), _escribir(expresion), palabras)
    return palabras


def valor_escrito(valor: Valor, idioma: Contenido, escritura: Escritura) -> str:
    """Número del estudio. En CMU van las fracciones, las raíces, π y las potencias."""
    if escritura is Escritura.SIGNOS:
        return escribir(valor)
    palabras = describir_valor(valor, idioma)
    if escritura is Escritura.PALABRAS or valor.es_infinito or valor.exacto is None or (
        valor.exacto.is_Integer or escribir_exacto(valor.exacto) is None):
        return palabras
    decimal = palabras.removeprefix(describir_expresion(valor.exacto, idioma))
    return expresion_escrita(valor.exacto, escritura, idioma) + decimal


def decimal_escrito(numero: float, idioma: Contenido, escritura: Escritura) -> str:
    """Número con 3 decimales como máximo. En CMU va la potencia de 10 de los muy grandes."""
    palabras = describir_decimal(numero, idioma)
    signos = escribir_aproximado(numero)
    mantisa, potencia, exponente = signos.partition("·10^")
    if escritura is not Escritura.CMU or not potencia:
        return palabras
    return _incrustar(
        f"{_numero(mantisa)}<mo>·</mo><msup><mn>10</mn>{_numero(exponente)}</msup>", signos,
        palabras)


def _numero(escrito: str) -> str:
    sin_signo = f"<mn>{escrito.removeprefix('-')}</mn>"
    return f"<mrow><mo>-</mo>{sin_signo}</mrow>" if escrito.startswith("-") else sin_signo


def _incrustar(mathml: str, signos: str, palabras: str) -> str:
    return incrustar(Formula(f"<math>{mathml}</math>", signos, palabras))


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
    if escritura is Escritura.CMU:
        return "\n".join(_en_cmu(t, funcion.nombre, idioma) for t in funcion.tramos)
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


def _en_cmu(tramo: Tramo, nombre: str, idioma: Contenido) -> str:
    """La fórmula y, si la hay, su condición: el «si» que las une es texto."""
    escrita = _incrustar(
        f"<mi>{nombre}</mi><mo>(</mo><mi>x</mi><mo>)</mo><mo>=</mo>"
        f"<mrow>{sympy_a_mathml(tramo.expresion)}</mrow>",
        f"{nombre}(x) = {_escribir(tramo.expresion)}",
        texto("igual", idioma, nombre=nombre, formula=describir_expresion(tramo.expresion, idioma)))
    if not (palabras := describir_condicion(tramo, idioma)):
        return escrita
    inferior, superior = (
        None if limite.valor.is_infinite else f"<mrow>{sympy_a_mathml(limite.valor)}</mrow>"
        for limite in (tramo.inferior, tramo.superior))
    mathml = condicion_escrita(
        "<mi>x</mi>", inferior, tramo.inferior.incluido, superior, tramo.superior.incluido)
    for signo, etiqueta in _RELACIONES.items():
        mathml = mathml.replace(f" {signo} ", etiqueta)
    return idioma.t("{formula}, si {condicion}").format(
        formula=escrita,
        condicion=_incrustar(mathml, _condicion_con_signos(tramo), f"x {palabras}"))


def _con_signos(tramo: Tramo, nombre: str, idioma: Contenido) -> str:
    formula = f"{nombre}(x) = {_escribir(tramo.expresion)}"
    if tramo.inferior.valor.is_infinite and tramo.superior.valor.is_infinite:
        return formula
    return idioma.t("{formula}, si {condicion}").format(
        formula=formula, condicion=_condicion_con_signos(tramo))


def _condicion_con_signos(tramo: Tramo) -> str:
    datos = [
        dato for limite in (tramo.inferior, tramo.superior)
        for dato in (None if limite.valor.is_infinite else _escribir(limite.valor), limite.incluido)
    ]
    return condicion_escrita("x", *datos)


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
