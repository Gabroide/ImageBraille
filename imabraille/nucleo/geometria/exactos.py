"""Cálculo con números exactos de sympy y, cuando no tienen una forma corta, con 30 cifras."""

from sympy import (
    Expr, Float, Rational, acos, asin, atan2, cos, expand, pi, radsimp, sin, sqrt, sqrtdenest, sympify,
)
from sympy.functions.elementary.trigonometric import (
    InverseTrigonometricFunction, TrigonometricFunction,
)

from imabraille.i18n import M_
from imabraille.nucleo.funciones.numeros import (
    Valor, escribir_aproximado, escribir_exacto, valor_aproximado, valor_exacto,
)

CIFRAS = 30
MAX_OPERACIONES = 60
TOLERANCIA = 1e-9

Numero = Expr | int
Vector = tuple[Expr, Expr]


class ErrorGeometria(ValueError):
    """Datos con los que no existe el elemento o con los que no se puede dibujar la figura."""


def leer(numero: Numero, nombre: str) -> Expr:
    """El número como expresión. Lanza `ErrorGeometria` si no es real."""
    expresion = sympify(numero)
    if expresion.free_symbols or not (expresion.is_number and expresion.is_finite):
        raise ErrorGeometria(M_("{nombre}: debe ser un número", nombre=nombre))
    if abs(complex(expresion.evalf(CIFRAS)).imag) > TOLERANCIA:
        raise ErrorGeometria(M_("{nombre}: debe ser un número real", nombre=nombre))
    return reducir(expresion)


def positivo(numero: Numero, nombre: str) -> Expr:
    """Como `leer`, pero debe ser mayor que 0."""
    expresion = leer(numero, nombre)
    if float(expresion) <= TOLERANCIA:
        raise ErrorGeometria(M_("{nombre}: debe ser mayor que 0", nombre=nombre))
    return expresion


def reducir(expresion: Expr) -> Expr:
    """Forma corta, o su aproximación si contiene alguna o no hay forma corta."""
    if expresion.is_Rational:
        return expresion
    if expresion.has(Float) or expresion.count_ops() > MAX_OPERACIONES:
        return expresion.evalf(CIFRAS)
    corta = sqrtdenest(radsimp(expand(expresion)))
    if corta.has(TrigonometricFunction, InverseTrigonometricFunction):
        return corta.evalf(CIFRAS)
    return corta


def escrito(numero: Expr) -> str:
    """Para los mensajes: «7», «√2» o «3,142»."""
    exacto = None if numero.has(Float) else escribir_exacto(numero)
    return exacto or escribir_aproximado(float(numero))


def a_valor(numero: Expr) -> Valor:
    """`Valor` para el informe, exacto si se conoce."""
    if numero.has(Float):
        return valor_aproximado(float(numero))
    return valor_exacto(numero)


def coseno(grados: Expr) -> Expr:
    return _de_angulo(cos, grados)


def seno(grados: Expr) -> Expr:
    return _de_angulo(sin, grados)


def _de_angulo(funcion: type[Expr], grados: Expr) -> Expr:
    """Exacto en los múltiplos de 15 grados; en otros, los radicales son muy largos y lentos."""
    if (grados / 15).is_Integer:
        return reducir(funcion(pi * grados / 180))
    return funcion(pi * grados.evalf(CIFRAS) / 180).evalf(CIFRAS)


def arco_coseno(valor: Expr) -> Expr:
    """Ángulo, en grados."""
    return _en_grados(acos(_entre_uno(valor)))


def arco_seno(valor: Expr) -> Expr:
    """Ángulo agudo, en grados."""
    return _en_grados(asin(_entre_uno(valor)))


def orientacion(v: Vector) -> Expr:
    """Ángulo del vector con la horizontal, en grados."""
    return _en_grados(atan2(v[1], v[0]))


def _entre_uno(valor: Expr) -> Expr:
    """Corrige el error de redondeo que saca un seno o un coseno de su rango."""
    if valor.has(Float):
        return Float(max(-1, min(1, valor)), CIFRAS)
    return valor


def _en_grados(radianes: Expr) -> Expr:
    grados = radianes * 180 / pi
    return grados if grados.is_Rational else grados.evalf(CIFRAS)


def resta(hasta: Vector, desde: Vector) -> Vector:
    return reducir(hasta[0] - desde[0]), reducir(hasta[1] - desde[1])


def longitud(v: Vector) -> Expr:
    return reducir(sqrt(reducir(v[0] ** 2 + v[1] ** 2)))


def cruz(u: Vector, v: Vector) -> Expr:
    """Producto vectorial: positivo si se gira de `u` a `v` en sentido antihorario."""
    return reducir(u[0] * v[1] - u[1] * v[0])


def es_cero(numero: Expr, escala: float = 1.0) -> bool:
    """Si es 0, con un margen proporcional a la escala."""
    return abs(float(numero)) <= TOLERANCIA * escala


def angulo_entre(u: Vector, v: Vector) -> Expr:
    """Ángulo de 0 a 180 grados entre dos vectores no nulos."""
    escalar = reducir(u[0] * v[0] + u[1] * v[1])
    modulos = float(longitud(u)) * float(longitud(v))
    if es_cero(escalar, modulos):
        return Rational(90)
    if es_cero(cruz(u, v), modulos):
        return Rational(0 if escalar > 0 else 180)
    cuadrados = reducir((u[0] ** 2 + u[1] ** 2) * (v[0] ** 2 + v[1] ** 2))
    return arco_coseno(reducir(escalar / sqrt(cuadrados)))


def girar(punto: Vector, grados: Expr) -> Vector:
    """El punto girado alrededor del origen en sentido antihorario."""
    c, s = coseno(grados), seno(grados)
    return reducir(punto[0] * c - punto[1] * s), reducir(punto[0] * s + punto[1] * c)
