"""Catálogo de tipos de función con sus parámetros, escritos como texto por el usuario."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from sympy import Expr, Integer

from imabraille.i18n import M_, N_, unir

from . import operaciones as op
from .expresiones import interpretar, leer_numero
from .operaciones import X, ErrorExpresion


class ErrorParametro(ValueError):
    """Valor no válido. `parametro` es el nombre del parámetro afectado."""

    def __init__(self, parametro: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.parametro = parametro


@dataclass(frozen=True)
class Parametro:
    """Dato de un tipo: `leer` pasa el texto a valor y `cumple` comprueba la restricción."""

    nombre: str
    etiqueta: str
    defecto: str
    leer: Callable[[str], Any] = leer_numero
    cumple: Callable[[Any], bool] = lambda valor: True
    restriccion: str = ""
    opciones: tuple[str, ...] = ()

    def valor(self, texto: str) -> Any:
        """Valor leído y comprobado. Lanza `ErrorParametro`."""
        try:
            valor = self.leer(texto)
        except ErrorExpresion as error:
            raise ErrorParametro(self.nombre, unir((self.etiqueta, error), ": ")) from error
        if not self.cumple(valor):
            raise ErrorParametro(self.nombre, self.restriccion)
        return valor


@dataclass(frozen=True)
class TipoFuncion:
    """Tipo de función: nombre visible, forma general y parámetros."""

    nombre: str
    forma: str
    parametros: tuple[Parametro, ...]
    formula: Callable[..., Expr]

    def construir(self, parametros: Mapping[str, str]) -> Expr:
        """Expresión con esos textos; los que faltan toman su valor por defecto."""
        sobran = set(parametros) - {p.nombre for p in self.parametros}
        if sobran:
            nombre = min(sobran)
            raise ErrorParametro(nombre, M_(
                "{tipo} no tiene el parámetro {nombre}", tipo=self.nombre, nombre=nombre))
        valores = {p.nombre: p.valor(parametros.get(p.nombre, p.defecto)) for p in self.parametros}
        return self.formula(**valores)


def _leer_coeficientes(texto: str) -> tuple[Expr, ...]:
    """Coeficientes separados por «;», desde el término independiente, sin ceros finales."""
    valores = []
    for i, parte in enumerate(texto.split(";"), 1):
        try:
            valores.append(leer_numero(parte))
        except ErrorExpresion as error:
            raise ErrorExpresion(M_("Coeficiente {i}: {error}", i=i, error=error)) from error
    while valores and valores[-1].is_zero:
        valores.pop()
    return tuple(valores)


def _polinomio(coeficientes: tuple[Expr, ...]) -> Expr:
    return op.sumar(*(op.multiplicar(a, X**i) for i, a in enumerate(coeficientes)))


def _lineal(m: Expr, n: Expr) -> Expr:
    return _polinomio((n, m))


def _exponencial(a: Expr, b: Expr, c: Expr, d: Expr, k: Expr) -> Expr:
    try:
        potencia = op.elevar(b, _lineal(c, d))
    except ErrorExpresion as error:  # con c = 0, un número demasiado grande
        raise ErrorParametro("d", M_("Término d: {error}", error=error)) from error
    return op.sumar(op.multiplicar(a, potencia), k)


def _logaritmica(a: Expr, b: Expr, c: Expr, d: Expr, k: Expr) -> Expr:
    if c.is_zero and not d.is_positive:
        raise ErrorParametro("d", M_("Si c es 0, d debe ser positivo: el logaritmo no existiría"))
    return op.sumar(op.multiplicar(a, op.logaritmo(_lineal(c, d), b)), k)


TRIGONOMETRICAS = {
    N_("seno"): op.seno, N_("coseno"): op.coseno, N_("tangente"): op.tangente}


def _trigonometrica(f: str, A: Expr, B: Expr, C: Expr, D: Expr) -> Expr:
    return op.sumar(op.multiplicar(A, TRIGONOMETRICAS[f](_lineal(B, C))), D)


def _absoluto(a: Expr, h: Expr, k: Expr) -> Expr:
    return op.sumar(op.multiplicar(a, op.valor_absoluto(X - h)), k)


def _raiz(a: Expr, n: Expr, h: Expr, k: Expr) -> Expr:
    return op.sumar(op.multiplicar(a, op.raiz(X - h, n)), k)


def _numero(nombre: str, etiqueta: str, defecto: str) -> Parametro:
    return Parametro(nombre, etiqueta, defecto)


def _no_cero(nombre: str, etiqueta: str, defecto: str) -> Parametro:
    return Parametro(nombre, etiqueta, defecto, cumple=lambda v: not v.is_zero,
                     restriccion=M_("El parámetro {nombre} debe ser distinto de 0", nombre=nombre))


def _coeficientes(nombre: str, que: str, defecto: str, cumple: Callable[[Any], bool],
                  restriccion: str) -> Parametro:
    etiqueta = M_(
        "{coeficientes}, desde el término independiente, separados por punto y coma",
        coeficientes=que)
    return Parametro(nombre, etiqueta, defecto, _leer_coeficientes, cumple, restriccion)


_BASE = Parametro("b", M_("Base b"), "e", cumple=lambda v: bool(v.is_positive) and v != Integer(1),
                  restriccion=M_("La base b debe ser positiva y distinta de 1"))
_INTERIOR = (
    _numero("c", M_("Coeficiente c de x"), "1"),
    _numero("d", M_("Término d sumado a c por x"), "0"),
)
_FACTOR = _numero("a", M_("Factor a"), "1")
_VERTICAL = _numero("k", M_("Desplazamiento vertical k"), "0")
_HORIZONTAL = _numero("h", M_("Desplazamiento horizontal h"), "0")

TIPOS: Mapping[str, TipoFuncion] = {
    "lineal": TipoFuncion(M_("Lineal"), "m·x + n", (
        _numero("m", M_("Pendiente m"), "1"), _numero("n", M_("Ordenada en el origen n"), "0"),
    ), _lineal),
    "cuadratica": TipoFuncion(M_("Cuadrática"), "a·x² + b·x + c", (
        _no_cero("a", M_("Coeficiente a de x al cuadrado"), "1"),
        _numero("b", M_("Coeficiente b de x"), "0"),
        _numero("c", M_("Término independiente c"), "0"),
    ), lambda a, b, c: _polinomio((c, b, a))),
    "polinomica": TipoFuncion(M_("Polinómica"), "a₀ + a₁x + … + aₙxⁿ", (
        _coeficientes("coeficientes", M_("Coeficientes"), "0; 0; 0; 1",
                      lambda v: 2 <= len(v) <= 7, M_("El grado del polinomio debe ser de 1 a 6")),
    ), _polinomio),
    "racional": TipoFuncion(M_("Racional"), "P(x) / Q(x)", (
        _coeficientes("P", M_("Coeficientes del numerador"), "1", lambda v: len(v) <= 5,
                      M_("El grado del numerador debe ser 4 como máximo")),
        _coeficientes("Q", M_("Coeficientes del denominador"), "0; 1", lambda v: 1 <= len(v) <= 5,
                      M_("El denominador no puede ser 0 y su grado debe ser 4 como máximo")),
    ), lambda P, Q: op.dividir(_polinomio(P), _polinomio(Q))),
    "exponencial": TipoFuncion(M_("Exponencial"), "a·b^(c·x + d) + k",
                               (_FACTOR, _BASE, *_INTERIOR, _VERTICAL), _exponencial),
    "logaritmica": TipoFuncion(M_("Logarítmica"), "a·log_b(c·x + d) + k",
                               (_FACTOR, _BASE, *_INTERIOR, _VERTICAL), _logaritmica),
    "trigonometrica": TipoFuncion(M_("Trigonométrica"), "A·f(B·x + C) + D", (
        Parametro("f", M_("Función f"), "seno", leer=str.strip, opciones=tuple(TRIGONOMETRICAS),
                  cumple=lambda v: v in TRIGONOMETRICAS,
                  restriccion=M_("La función f debe ser seno, coseno o tangente")),
        _numero("A", M_("Amplitud A"), "1"),
        _no_cero("B", M_("Coeficiente B de x"), "1"),
        _numero("C", M_("Desfase C"), "0"),
        _numero("D", M_("Desplazamiento vertical D"), "0"),
    ), _trigonometrica),
    "absoluto": TipoFuncion(M_("Valor absoluto"), "a·|x − h| + k",
                            (_FACTOR, _HORIZONTAL, _VERTICAL), _absoluto),
    "raiz": TipoFuncion(M_("Raíz"), "a·ⁿ√(x − h) + k", (
        _FACTOR,
        Parametro("n", M_("Índice n de la raíz"), "2",
                  cumple=lambda v: bool(v.is_Integer) and v >= 2,
                  restriccion=M_("El índice n debe ser un número entero mayor o igual que 2")),
        _HORIZONTAL, _VERTICAL,
    ), _raiz),
    "libre": TipoFuncion(M_("Expresión libre"), M_("Expresión en x"), (
        Parametro("expresion", M_("Expresión"), "x", leer=interpretar),
    ), lambda expresion: expresion),
}
