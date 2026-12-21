"""Texto del usuario → expresión sympy.

El texto se divide en símbolos de una lista blanca y se comprueba su gramática antes de llegar
a sympy, que usa `eval`. A sympy solo le llegan nombres propios (`n3`, `f5`) y operadores.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum, auto

from sympy import Add, E, Expr, Function, Integer, Mul, Pow, Rational, Symbol, pi
from sympy.core.function import AppliedUndef
from sympy.parsing.sympy_parser import convert_xor, implicit_multiplication, parse_expr

from imabraille.i18n import M_
from . import operaciones as op
from .operaciones import X, ErrorExpresion

MAX_CARACTERES = 200
CONSTANTES = {"pi": pi, "e": E}


@dataclass(frozen=True)
class _Funcion:
    """Función admitida, con el mínimo y el máximo de argumentos."""

    calcular: Callable[..., Expr]
    minimo: int = 1
    maximo: int = 1
    ejemplo: str = ""


_SENO = _Funcion(op.seno)
FUNCIONES: Mapping[str, _Funcion] = {
    "sen": _SENO,
    "sin": _SENO,
    "cos": _Funcion(op.coseno),
    "tan": _Funcion(op.tangente),
    "ln": _Funcion(op.logaritmo),
    "log": _Funcion(op.logaritmo, 2, 2, "log(x; 10)"),
    "raiz": _Funcion(lambda radicando, indice=Integer(2): op.raiz(radicando, indice), 1, 2),
    "abs": _Funcion(op.valor_absoluto),
    "exp": _Funcion(lambda exponente: op.elevar(E, exponente)),
}


class _Clase(Enum):
    NUMERO = auto()
    VARIABLE = auto()
    FUNCION = auto()
    OPERADOR = auto()
    SIGNO = auto()


@dataclass(frozen=True)
class _Simbolo:
    clase: _Clase
    texto: str
    posicion: int  # desde 1


_PATRON = re.compile(
    r"(?P<numero>[0-9]+(?:[.,][0-9]+)?)|(?P<nombre>[^\W\d_]+)"
    r"|(?P<operador>[-+*/^])|(?P<signo>[();])"
)


def interpretar(texto: str) -> Expr:
    """Expresión en la variable `X`. Lanza `ErrorExpresion`, con la posición si se conoce."""
    simbolos = _separar(texto)
    _comprobar_gramatica(simbolos)
    return _construir(_analizar(simbolos), simbolos)


def leer_numero(texto: str) -> Expr:
    """Número exacto: entero, con coma o punto decimal, fracción, `pi`, `e` u operaciones."""
    for simbolo in _separar(texto):
        if simbolo.clase is _Clase.VARIABLE:
            raise ErrorExpresion(M_("Debe ser un número, sin la variable x"), simbolo.posicion)
    return interpretar(texto)


def _separar(texto: str) -> list[_Simbolo]:
    """Divide el texto en símbolos permitidos; cualquier otra cosa es un error."""
    if len(texto) > MAX_CARACTERES:
        raise ErrorExpresion(M_(
            "La expresión tiene más de {maximo} caracteres", maximo=MAX_CARACTERES))
    simbolos: list[_Simbolo] = []
    i = 0
    while i < len(texto):
        if texto[i].isspace():
            i += 1
            continue
        hallado = _PATRON.match(texto, i)
        if hallado is None:
            raise ErrorExpresion(M_("Símbolo no permitido «{texto}»", texto=texto[i]), i + 1)
        simbolos.append(_Simbolo(_clasificar(hallado, i + 1), hallado[0].lower(), i + 1))
        i = hallado.end()
    if not simbolos:
        raise ErrorExpresion(M_("Falta escribir un valor"))
    return simbolos


def _clasificar(hallado: re.Match[str], posicion: int) -> _Clase:
    """Clase del símbolo. Los nombres tienen que estar en la lista blanca."""
    if hallado.lastgroup != "nombre":
        return _Clase[str(hallado.lastgroup).upper()]
    nombre = hallado[0].lower()
    if nombre == "x":
        return _Clase.VARIABLE
    if nombre in CONSTANTES:
        return _Clase.NUMERO
    if nombre in FUNCIONES:
        return _Clase.FUNCION
    raise ErrorExpresion(M_("No se reconoce el nombre «{texto}»", texto=hallado[0]), posicion)


def _comprobar_gramatica(simbolos: list[_Simbolo]) -> None:
    """Paréntesis, operandos y número de argumentos, con la posición de cada error."""
    abiertos: list[tuple[_Simbolo, _Simbolo | None]] = []  # paréntesis y su función
    argumentos: list[int] = []
    anterior: _Simbolo | None = None
    hay_valor = False  # lo anterior es un operando completo
    for s in simbolos:
        if anterior and anterior.clase is _Clase.FUNCION and s.texto != "(":
            raise ErrorExpresion(
                M_("Falta un paréntesis después de «{texto}»", texto=anterior.texto), s.posicion
            )
        if s.texto == "(":
            funcion = anterior if anterior and anterior.clase is _Clase.FUNCION else None
            abiertos.append((s, funcion))
            argumentos.append(1)
            hay_valor = False
        elif s.clase is _Clase.SIGNO:  # «)» o «;»
            if not abiertos:
                que = M_("Paréntesis cerrado sin abrir") if s.texto == ")" else M_("Punto y coma suelto")
                raise ErrorExpresion(que, s.posicion)
            if not hay_valor:
                raise ErrorExpresion(M_(
                    "Falta un valor antes de «{texto}»", texto=s.texto), s.posicion)
            if s.texto == ";":
                if abiertos[-1][1] is None:
                    raise ErrorExpresion(M_("Punto y coma fuera de una función"), s.posicion)
                argumentos[-1] += 1
                hay_valor = False
            else:
                _comprobar_argumentos(abiertos.pop()[1], argumentos.pop())
        elif s.clase is _Clase.OPERADOR:
            if not hay_valor and s.texto not in "+-":
                raise ErrorExpresion(M_(
                    "Falta un valor antes de «{texto}»", texto=s.texto), s.posicion)
            hay_valor = False
        else:
            if hay_valor and s.texto[0].isdigit():
                raise ErrorExpresion(M_(
                    "Falta un operador antes de «{texto}»", texto=s.texto), s.posicion)
            hay_valor = s.clase is not _Clase.FUNCION
        anterior = s
    if abiertos:
        raise ErrorExpresion(M_("Paréntesis sin cerrar"), abiertos[-1][0].posicion)
    if not hay_valor:
        raise ErrorExpresion(M_("Falta un valor después de «{texto}»", texto=simbolos[-1].texto),
                             simbolos[-1].posicion)


def _comprobar_argumentos(funcion: _Simbolo | None, cuantos: int) -> None:
    if funcion is None:
        return
    datos = FUNCIONES[funcion.texto]
    if cuantos > datos.maximo:
        raise ErrorExpresion(M_(
            "Sobran valores en «{texto}»", texto=funcion.texto), funcion.posicion)
    if cuantos < datos.minimo:
        raise ErrorExpresion(
            M_("Faltan valores en «{texto}», por ejemplo {ejemplo}",
               texto=funcion.texto, ejemplo=datos.ejemplo), funcion.posicion
        )


def _analizar(simbolos: list[_Simbolo]) -> Expr:
    """Árbol sin evaluar. Números y funciones van como `n` y `f` más su índice en la lista."""
    nombres: dict[str, object] = {"x": Symbol("x")}
    partes: list[str] = []
    for i, s in enumerate(simbolos):
        if s.clase is _Clase.NUMERO:
            partes.append(f"n{i}")
            nombres[partes[-1]] = Symbol(partes[-1])
        elif s.clase is _Clase.FUNCION:
            partes.append(f"f{i}")
            nombres[partes[-1]] = Function(partes[-1])
        else:
            partes.append("," if s.texto == ";" else s.texto)
    return parse_expr(
        " ".join(partes),
        local_dict=nombres,
        global_dict={"__builtins__": {}, "Add": Add, "Mul": Mul, "Pow": Pow},
        transformations=(implicit_multiplication, convert_xor),
        evaluate=False,
    )


def _construir(nodo: Expr, simbolos: list[_Simbolo]) -> Expr:
    """Rehace el árbol con los valores reales y las operaciones que conservan el dominio."""
    if nodo.is_Symbol:
        return X if nodo.name == "x" else _valor(simbolos[int(nodo.name[1:])].texto)
    if not nodo.args:
        return nodo
    argumentos = [_construir(a, simbolos) for a in nodo.args]
    if isinstance(nodo, AppliedUndef):
        funcion = simbolos[int(nodo.func.__name__[1:])]
        try:
            return FUNCIONES[funcion.texto].calcular(*argumentos)
        except ErrorExpresion as error:
            raise ErrorExpresion(error.mensaje, funcion.posicion) from error
    if nodo.is_Pow:
        return op.elevar(*argumentos)
    return op.sumar(*argumentos) if nodo.is_Add else op.multiplicar(*argumentos)


def _valor(texto: str) -> Expr:
    """Constante o número decimal como fracción exacta."""
    return CONSTANTES.get(texto) or Rational(texto.replace(",", "."))
