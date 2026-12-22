"""Funciones escritas como en GeoGebra → tramos con la sintaxis del analizador del programa.

`If(cond, a, b)` y sus variantes dan un tramo por intervalo. Los límites y su inclusión salen de
las desigualdades, que deben comparar x con números.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from sympy import FiniteSet, Intersection, Interval, S, Set, Union, oo

from imabraille.i18n import M_
from imabraille.nucleo.funciones.definicion import DatosLimite, DatosTramo
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.operaciones import ErrorExpresion

X = "x"
INFINITO = "∞"
_SI = {"If", "IfElse", "Si"}
_SUPERINDICES = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_EXPONENTE = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+")
_SIGNOS = {
    "≤": "<=", "≥": ">=", "∧": "&&", "∨": "||", "≟": "==", "≠": "!=", "·": "*", "×": "*",
    "÷": "/", "−": "-", "[": "(", "]": ")", "{": "(", "}": ")"}
_SIMBOLO = re.compile(
    r"\s*(?:(?P<numero>(?:\d+(?:\.\d*)?|\.\d+)(?:E[-+]?\d+)?)"
    r"|(?P<nombre>[^\W\d](?:_\{[^}]*\}|\w)*['′]*)"
    r"|(?P<signo><=|>=|&&|\|\||==|!=|[-+*/^(),<>°∞]))")
_CABECERA = re.compile(r"\s*[^\W\d][^=(<>]*\(\s*([^\W\d]\w*)\s*\)\s*=(?!=)")
_NOMBRE_Y = re.compile(r"\s*[^\W\d][^:=<>(]*:\s*(?:y\s*=(?!=))?")
# Función de GeoGebra → texto con sus argumentos puestos.
_FUNCIONES = {
    ("sqrt", 1): "raiz({0})", ("cbrt", 1): "raiz({0};3)", ("nroot", 2): "raiz({0};{1})",
    ("abs", 1): "abs({0})", ("exp", 1): "exp({0})", ("ln", 1): "ln({0})",
    ("lg", 1): "log({0};10)", ("log10", 1): "log({0};10)", ("ld", 1): "log({0};2)",
    ("log2", 1): "log({0};2)", ("log", 2): "log({1};{0})", ("sin", 1): "sen({0})",
    ("sen", 1): "sen({0})", ("cos", 1): "cos({0})", ("tan", 1): "tan({0})", ("tg", 1): "tan({0})",
    ("sec", 1): "(1/cos({0}))", ("csc", 1): "(1/sen({0}))", ("cosec", 1): "(1/sen({0}))",
    ("cot", 1): "(cos({0})/sen({0}))",
}
_NOMBRES_FUNCIONES = {nombre for nombre, _ in _FUNCIONES}
_CONSTANTES = {"π": "pi", "pi": "pi", "ℯ": "e", "e": "e"}
_COMPARACIONES = {"<", ">", "<=", ">=", "==", "!="}

Simbolos = list[str]


@dataclass
class Entorno:
    """Lo definido antes en la construcción: valor de cada número y cuerpo de cada función.

    `usados` reúne los números que se han sustituido por su valor.
    """

    numeros: Mapping[str, float] = field(default_factory=dict)
    funciones: dict[str, Simbolos] = field(default_factory=dict)
    usados: set[str] = field(default_factory=set)


def traducir_funcion(nombre: str, texto: str, entorno: Entorno) -> tuple[DatosTramo, ...]:
    """Tramos de «f(x) = …», que queda en `entorno` para las siguientes.

    Lanza `ErrorExpresion` si usa algo que el programa no admite.
    """
    cabecera = _CABECERA.match(texto) or _NOMBRE_Y.match(texto)
    variable = cabecera[1] if cabecera and cabecera.re is _CABECERA else X
    cuerpo = _separar(texto[cabecera.end():] if cabecera else texto)
    cuerpo = [X if s == variable else s for s in cuerpo]
    entorno.funciones[nombre] = cuerpo
    tramos = []
    for formula, donde in _ramas(cuerpo, S.Reals, entorno):
        tramos += [_tramo(formula, i) for i in _intervalos(donde)]
    if not tramos:
        raise ErrorExpresion(M_("Ninguna condición se cumple para algún intervalo de x"))
    return tuple(tramos)


def decimal(numero: float | str) -> str:
    """Con coma, sin exponente y sin el ruido de los últimos decimales."""
    return format(Decimal(f"{float(numero):.10g}"), "f").replace(".", ",")


def _separar(texto: str) -> Simbolos:
    """Símbolos con una sola escritura para cada signo."""
    texto = _EXPONENTE.sub(lambda e: f"^({e[0].translate(_SUPERINDICES)})", texto)
    # Las llaves de un subíndice, «a_{1}», son parte del nombre.
    texto = re.sub(r"(?<!_)\{", "(", texto)
    for signo, otro in _SIGNOS.items():
        if signo not in "{}":
            texto = texto.replace(signo, otro)
    simbolos, i = [], 0
    texto = texto.rstrip()
    while i < len(texto):
        hallado = _SIMBOLO.match(texto, i)
        if hallado is None:
            raise ErrorExpresion(M_("Símbolo no permitido «{texto}»", texto=texto[i:].strip()[0]))
        simbolos.append(hallado[0].strip())
        i = hallado.end()
    if not simbolos:
        raise ErrorExpresion(M_("Falta escribir un valor"))
    return simbolos


def _cierre(simbolos: Simbolos, abre: int) -> int:
    """Posición del paréntesis que cierra el de `abre`."""
    nivel = 0
    for i in range(abre, len(simbolos)):
        nivel += (simbolos[i] == "(") - (simbolos[i] == ")")
        if nivel == 0:
            return i
    raise ErrorExpresion(M_("Paréntesis sin cerrar"))


def _partir(simbolos: Simbolos, signo: str) -> list[Simbolos]:
    """Partes entre los signos que no están dentro de un paréntesis."""
    partes: list[Simbolos] = [[]]
    nivel = 0
    for s in simbolos:
        nivel += (s == "(") - (s == ")")
        if s == signo and nivel == 0:
            partes.append([])
        else:
            partes[-1].append(s)
    return partes


def _sin_parentesis(simbolos: Simbolos) -> Simbolos:
    while simbolos and simbolos[0] == "(" and _cierre(simbolos, 0) == len(simbolos) - 1:
        simbolos = simbolos[1:-1]
    return simbolos


# Funciones a trozos.

def _ramas(cuerpo: Simbolos, donde: Set, entorno: Entorno) -> list[tuple[str, Set]]:
    """Fórmulas del cuerpo y dónde vale cada una. En un `If` manda la primera condición cierta."""
    cuerpo = _sin_parentesis(cuerpo)
    # Una función definida a trozos y citada tal cual, «g(x) = f(x)».
    if len(cuerpo) == 4 and cuerpo[0] in entorno.funciones and cuerpo[1:] == ["(", X, ")"]:
        return _ramas(entorno.funciones[cuerpo[0]], donde, entorno)
    if not (
        len(cuerpo) > 1 and cuerpo[0] in _SI and cuerpo[1] == "("
        and _cierre(cuerpo, 1) == len(cuerpo) - 1
    ):
        return [(_formula(cuerpo, entorno), donde)]
    partes = _partir(cuerpo[2:-1], ",")
    if len(partes) < 2:
        raise ErrorExpresion(M_("Faltan valores en «{texto}»", texto=cuerpo[0]))
    ramas, resto = [], donde
    for condicion, rama in zip(partes[::2], partes[1::2]):
        cumple = _condicion(condicion, entorno)
        ramas += _ramas(rama, Intersection(resto, cumple), entorno)
        resto = Intersection(resto, cumple.complement(S.Reals))
    if len(partes) % 2:
        ramas += _ramas(partes[-1], resto, entorno)
    return ramas


def _condicion(simbolos: Simbolos, entorno: Entorno) -> Set:
    """Valores de x que la cumplen."""
    simbolos = _sin_parentesis(simbolos)
    for signo, juntar in (("||", Union), ("&&", Intersection)):
        partes = _partir(simbolos, signo)
        if len(partes) > 1:
            return juntar(*(_condicion(p, entorno) for p in partes))
    terminos: list[Simbolos] = [[]]
    signos = []
    for s in simbolos:
        if s in _COMPARACIONES:
            signos.append(s)
            terminos.append([])
        else:
            terminos[-1].append(s)
    if not signos:
        raise ErrorExpresion(M_("Una condición debe comparar x con un número"))
    return Intersection(*(
        _comparacion(a, signo, b, entorno) for a, signo, b in zip(terminos, signos, terminos[1:])))


def _comparacion(uno: Simbolos, signo: str, otro: Simbolos, entorno: Entorno) -> Set:
    uno, otro = _sin_parentesis(uno), _sin_parentesis(otro)
    if otro == [X]:
        uno, otro = otro, uno
        signo = signo.translate(str.maketrans("<>", "><"))
    if uno != [X] or not otro or X in otro:
        raise ErrorExpresion(M_("Una condición debe comparar x con un número"))
    if INFINITO in otro:
        numero = -oo if otro[0] == "-" else oo
    else:
        numero = leer_numero(_formula(otro, entorno))
    if signo in ("==", "!="):
        igual = FiniteSet(numero)
        return igual if signo == "==" else igual.complement(S.Reals)
    if signo[0] == "<":
        return Interval(-oo, numero, right_open=signo == "<")
    return Interval(numero, oo, left_open=signo == ">")


def _intervalos(donde: Set) -> list[Interval]:
    """Los del conjunto. Lanza `ErrorExpresion` si tiene puntos sueltos, que no son un tramo."""
    partes = donde.args if isinstance(donde, Union) else (donde,)
    intervalos = [p for p in partes if p is not S.EmptySet]
    if not all(isinstance(p, Interval) or p is S.Reals for p in intervalos):
        raise ErrorExpresion(M_("Un tramo no puede ser un solo punto"))
    return [Interval(-oo, oo) if p is S.Reals else p for p in intervalos]


def _tramo(formula: str, donde: Interval) -> DatosTramo:
    return DatosTramo(
        "libre", {"expresion": formula}, _limite(donde.start, not donde.left_open),
        _limite(donde.end, not donde.right_open))


def _limite(valor: object, incluido: bool) -> DatosLimite:
    if valor in (oo, -oo):
        return DatosLimite()
    if valor.is_Integer:
        return DatosLimite(False, str(valor), incluido)
    exacto = str(valor).replace("**", "^").replace("sqrt(", "raiz(")
    if valor.is_Rational and valor == leer_numero(decimal(float(valor))):
        exacto = decimal(float(valor))
    return DatosLimite(False, exacto, incluido)


# Fórmulas.

def _formula(simbolos: Simbolos, entorno: Entorno, argumento: str = X) -> str:
    """Texto para el analizador del programa, con `argumento` en el lugar de x."""
    partes: list[str] = []
    hay_valor = False  # lo anterior es un operando completo: falta el signo de multiplicar
    i = 0
    while i < len(simbolos):
        s = simbolos[i]
        if s in ("+", "-", "*", "/", "^"):
            partes.append(s)
            hay_valor = False
        elif s == "°":
            partes.append("*(pi/180)")
        elif s in _SI:
            raise ErrorExpresion(M_("«{texto}» solo se admite como función entera", texto=s))
        elif s == "(":
            fin = _cierre(simbolos, i)
            dentro = _formula(simbolos[i + 1:fin], entorno, argumento)
            sobran = simbolos[i - 1:i] == ["^"] and dentro.isdigit()  # «x^(2)»
            partes += ["*"] * hay_valor + [dentro if sobran else f"({dentro})"]
            hay_valor, i = True, fin
        elif s[0].isalpha() or s[0].isdigit() or s[0] in "._":
            texto, i = _operando(simbolos, i, entorno, argumento)
            partes += ["*"] * hay_valor + [texto]
            hay_valor = True
        else:
            raise ErrorExpresion(M_("Símbolo no permitido «{texto}»", texto=s))
        i += 1
    return "".join(partes)


def _operando(
    simbolos: Simbolos, i: int, entorno: Entorno, argumento: str
) -> tuple[str, int]:
    """Número, constante, variable o función con sus argumentos, y dónde acaba."""
    s = simbolos[i]
    if s[0].isdigit() or s[0] == ".":
        return decimal(s), i
    if s == X:
        return argumento, i
    if s in entorno.funciones or s in _NOMBRES_FUNCIONES:
        exponente = ""
        if simbolos[i + 1:i + 3] == ["^", "("]:  # «sin²(x)»
            fin = _cierre(simbolos, i + 2)
            exponente, i = "".join(simbolos[i + 3:fin]), fin
            if not exponente.isdigit():  # «sin⁻¹(x)» es la función inversa
                raise ErrorExpresion(M_("No se reconoce el nombre «{texto}»", texto=f"{s}^{exponente}"))
        if simbolos[i + 1:i + 2] == ["("]:
            fin = _cierre(simbolos, i + 1)
            valores = [
                _formula(p, entorno, argumento) for p in _partir(simbolos[i + 2:fin], ",")]
            texto = _llamada(s, valores, entorno)
            return (f"{texto}^{exponente}" if exponente else texto), fin
    if s in entorno.numeros:
        entorno.usados.add(s)
        valor = decimal(entorno.numeros[s])
        return (f"({valor})" if valor.startswith("-") else valor), i
    if s in _CONSTANTES:
        return _CONSTANTES[s], i
    raise ErrorExpresion(M_("No se reconoce el nombre «{texto}»", texto=s))


def _llamada(nombre: str, valores: Sequence[str], entorno: Entorno) -> str:
    if nombre in entorno.funciones:
        if len(valores) != 1:
            raise ErrorExpresion(M_("Sobran valores en «{texto}»", texto=nombre))
        dentro = valores[0] if valores[0] == X else f"({valores[0]})"
        return f"({_formula(entorno.funciones[nombre], entorno, dentro)})"
    plantilla = _FUNCIONES.get((nombre, len(valores)))
    if plantilla is None:  # también «log(x)», que según la versión es decimal o natural
        raise ErrorExpresion(M_("No se reconoce el nombre «{texto}»", texto=nombre))
    return plantilla.format(*valores)
