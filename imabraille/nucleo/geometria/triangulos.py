"""Resolución de triángulos. El lado a es el opuesto al vértice A, y los ángulos van en grados."""

from dataclasses import dataclass

from sympy import Expr, Integer, sqrt

from imabraille.i18n import M_
from .exactos import (
    TOLERANCIA, ErrorGeometria, Numero, arco_coseno, arco_seno, coseno, escrito, positivo, reducir,
    seno,
)


@dataclass(frozen=True)
class Medidas:
    """Lados a, b y c, y ángulos en A, B y C."""

    lados: tuple[Expr, Expr, Expr]
    angulos: tuple[Expr, Expr, Expr]

    @property
    def area(self) -> Expr:
        """Con la fórmula de Herón, que es exacta si lo son los lados."""
        a2, b2, c2 = (reducir(lado**2) for lado in self.lados)
        return reducir(sqrt(reducir(4 * b2 * c2 - reducir(b2 + c2 - a2) ** 2)) / 4)


def lado_lado_lado(a: Numero, b: Numero, c: Numero) -> Medidas:
    """Triángulo con esos tres lados."""
    lados = tuple(
        positivo(x, M_("Lado {letra}", letra=n)) for x, n in zip((a, b, c), "abc"))
    mayor = max(range(3), key=lambda i: float(lados[i]))
    uno, otro = (lados[i] for i in range(3) if i != mayor)
    if float(uno + otro - lados[mayor]) <= TOLERANCIA * float(lados[mayor]):
        raise ErrorGeometria(M_(
            "Con esos lados no existe el triángulo: {uno} + {otro} no es mayor que {mayor}",
            uno=escrito(uno), otro=escrito(otro), mayor=escrito(lados[mayor])))
    a, b, c = lados
    return Medidas(lados, (_angulo(a, b, c), _angulo(b, c, a), _angulo(c, a, b)))


def lado_angulo_lado(b: Numero, angulo_a: Numero, c: Numero) -> Medidas:
    """Triángulo con dos lados y el ángulo A, que está entre ellos."""
    b, c = positivo(b, M_("Lado {letra}", letra="b")), positivo(c, M_("Lado {letra}", letra="c"))
    angulo_a = _leer_angulo(angulo_a, "A")
    a = reducir(sqrt(reducir(b**2 + c**2 - 2 * b * c * coseno(angulo_a))))
    angulo_b = _angulo(b, c, a)
    return Medidas((a, b, c), (angulo_a, angulo_b, reducir(180 - angulo_a - angulo_b)))


def angulo_lado_angulo(angulo_a: Numero, c: Numero, angulo_b: Numero) -> Medidas:
    """Triángulo con el lado c y los ángulos de sus dos extremos, A y B."""
    angulo_a, angulo_b = _leer_angulo(angulo_a, "A"), _leer_angulo(angulo_b, "B")
    c = positivo(c, M_("Lado {letra}", letra="c"))
    if float(angulo_a + angulo_b) >= 180 - TOLERANCIA:
        raise ErrorGeometria(M_(
            "Con esos ángulos no existe el triángulo: {angulo_a} + {angulo_b} no es menor que 180",
            angulo_a=escrito(angulo_a), angulo_b=escrito(angulo_b)))
    return _con_angulos(c, angulo_a, angulo_b)


def lado_lado_angulo(a: Numero, b: Numero, angulo_a: Numero) -> tuple[Medidas, ...]:
    """Triángulos con los lados a y b y el ángulo A, opuesto al primero.

    En el caso ambiguo hay dos; el primero es el que tiene agudo el ángulo B.
    """
    a, b = positivo(a, M_("Lado {letra}", letra="a")), positivo(b, M_("Lado {letra}", letra="b"))
    angulo_a = _leer_angulo(angulo_a, "A")
    altura = reducir(b * seno(angulo_a))
    diferencia = float(a - altura) / float(b)
    if diferencia < -TOLERANCIA:
        raise ErrorGeometria(M_(
            "Con esos datos no existe el triángulo: el lado a mide {a} y debe medir al "
            "menos {altura}", a=escrito(a), altura=escrito(altura)))
    recto = abs(diferencia) <= TOLERANCIA
    agudo = Integer(90) if recto else arco_seno(reducir(altura / a))
    soluciones = []
    for angulo_b in (agudo,) if recto else (agudo, reducir(180 - agudo)):
        angulo_c = reducir(180 - angulo_a - angulo_b)
        if float(angulo_c) > 1e-7:
            c = reducir(a * seno(angulo_c) / seno(angulo_a))
            soluciones.append(Medidas((a, b, c), (angulo_a, angulo_b, angulo_c)))
    if not soluciones:
        raise ErrorGeometria(M_(
            "Con esos datos no existe el triángulo: si el ángulo A es recto u obtuso, el lado a "
            "debe ser mayor que b, y {a} no es mayor que {b}", a=escrito(a), b=escrito(b)))
    return tuple(soluciones)


def _con_angulos(c: Expr, angulo_a: Expr, angulo_b: Expr) -> Medidas:
    angulo_c = reducir(180 - angulo_a - angulo_b)
    a, b = (reducir(c * seno(angulo) / seno(angulo_c)) for angulo in (angulo_a, angulo_b))
    return Medidas((a, b, c), (angulo_a, angulo_b, angulo_c))


def _angulo(opuesto: Expr, uno: Expr, otro: Expr) -> Expr:
    """Ley del coseno."""
    return arco_coseno(reducir(reducir(uno**2 + otro**2 - opuesto**2) / (2 * uno * otro)))


def _leer_angulo(grados: Numero, nombre: str) -> Expr:
    angulo = positivo(grados, M_("Ángulo {nombre}", nombre=nombre))
    if float(angulo) >= 180 - TOLERANCIA:
        raise ErrorGeometria(M_("Ángulo {nombre}: debe ser menor que 180 grados", nombre=nombre))
    return angulo
