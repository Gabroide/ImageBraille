"""Polígonos definidos por sus medidas en lugar de por sus vértices."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from sympy import Expr, Integer, Rational, pi, sin, tan

from imabraille.i18n import M_
from .elementos import Poligono, Punto, TipoPoligono
from .exactos import (
    CIFRAS, TOLERANCIA, ErrorGeometria, Numero, Vector, coseno, escrito, girar, leer, positivo, reducir,
    seno,
)
from .triangulos import Medidas

MAX_LADOS = 30
# Regulares con medidas exactas cortas.
CON_RADICALES = (3, 4, 5, 6, 8, 10, 12)
CERO = Integer(0)
RECTO = Integer(90)


@dataclass(frozen=True)
class Sitio:
    """Dónde va el polígono: su primer vértice (el centro, en los regulares), giro y nombres."""

    punto: Punto = Punto(0, 0)
    giro: Numero = 0
    nombres: Sequence[str] = ()


ORIGEN = Sitio()


def triangulo(medidas: Medidas, sitio: Sitio = ORIGEN) -> Poligono:
    """Triángulo resuelto, con los vértices A, B y C en ese orden y AB en la base."""
    a, b, c = medidas.lados
    tercero = (reducir((b**2 + c**2 - a**2) / (2 * c)), reducir(2 * medidas.area / c))
    return _colocar(
        TipoPoligono.TRIANGULO, [(CERO, CERO), (c, CERO), tercero], sitio, (c, a, b),
        medidas.angulos, medidas.area)


def rectangulo(base: Numero, altura: Numero, sitio: Sitio = ORIGEN) -> Poligono:
    """Rectángulo con la base horizontal, antes de girarlo."""
    base, altura = positivo(base, M_("Base")), positivo(altura, M_("Altura"))
    return _paralelogramo(TipoPoligono.RECTANGULO, base, altura, RECTO, sitio)


def cuadrado(lado: Numero, sitio: Sitio = ORIGEN) -> Poligono:
    """Cuadrado con un lado horizontal, antes de girarlo."""
    lado = positivo(lado, M_("Lado"))
    return _paralelogramo(TipoPoligono.CUADRADO, lado, lado, RECTO, sitio)


def rombo(lado: Numero, angulo: Numero, sitio: Sitio = ORIGEN) -> Poligono:
    """Rombo con su lado y el ángulo del primer vértice."""
    lado = positivo(lado, M_("Lado"))
    return _paralelogramo(TipoPoligono.ROMBO, lado, lado, _angulo(angulo), sitio)


def rombo_por_diagonales(una: Numero, otra: Numero, sitio: Sitio = ORIGEN) -> Poligono:
    """Rombo con la primera diagonal horizontal, desde el primer vértice."""
    x = positivo(una, M_("Primera diagonal")) / 2
    y = positivo(otra, M_("Segunda diagonal")) / 2
    return _colocar(TipoPoligono.ROMBO, [(CERO, CERO), (x, -y), (2 * x, CERO), (x, y)], sitio)


def paralelogramo(uno: Numero, otro: Numero, angulo: Numero, sitio: Sitio = ORIGEN) -> Poligono:
    """Paralelogramo con dos lados y el ángulo que forman en el primer vértice."""
    uno, otro = positivo(uno, M_("Primer lado")), positivo(otro, M_("Segundo lado"))
    return _paralelogramo(TipoPoligono.PARALELOGRAMO, uno, otro, _angulo(angulo), sitio)


def trapecio(
    base_mayor: Numero, base_menor: Numero, altura: Numero,
    desplazamiento: Numero | None = None, sitio: Sitio = ORIGEN,
) -> Poligono:
    """Trapecio isósceles o, con desplazamiento, con la base menor a esa distancia del inicio.

    Un desplazamiento de 0 da un trapecio rectángulo.
    """
    mayor, menor = positivo(base_mayor, M_("Base mayor")), positivo(base_menor, M_("Base menor"))
    altura = positivo(altura, M_("Altura"))
    if float(mayor - menor) <= TOLERANCIA:
        raise ErrorGeometria(M_(
            "La base mayor, {mayor}, debe ser mayor que la base menor, {menor}",
            mayor=escrito(mayor), menor=escrito(menor)))
    if desplazamiento is None:
        x = reducir((mayor - menor) / 2)
    else:
        x = leer(desplazamiento, M_("Desplazamiento"))
    locales = [(CERO, CERO), (mayor, CERO), (reducir(x + menor), altura), (x, altura)]
    return _colocar(TipoPoligono.TRAPECIO, locales, sitio)


def regular(
    lados: int, lado: Numero | None = None, radio: Numero | None = None, sitio: Sitio = ORIGEN
) -> Poligono:
    """Polígono regular, con su lado o con su radio, y un lado abajo antes de girarlo."""
    if not 3 <= lados <= MAX_LADOS:
        raise ErrorGeometria(M_(
            "Un polígono regular debe tener de 3 a {maximo} lados", maximo=MAX_LADOS))
    if (lado is None) == (radio is None):
        raise ErrorGeometria(M_("Dé el lado o el radio del polígono regular, solo uno de los dos"))
    mitad = pi / lados
    if lados not in CON_RADICALES:
        mitad = mitad.evalf(CIFRAS)
    if radio is None:
        lado = positivo(lado, M_("Lado"))
        radio = reducir(lado / (2 * sin(mitad)))
        area = lados * lado**2 / (4 * tan(mitad))
    else:
        radio = positivo(radio, M_("Radio"))
        lado = reducir(2 * radio * sin(mitad))
        area = lados * radio**2 * sin(2 * mitad) / 2
    primero = -90 - Rational(180, lados)
    direcciones = [primero + Rational(360 * i, lados) for i in range(lados)]
    if 180 % (15 * lados):
        radio = radio.evalf(CIFRAS)  # las coordenadas no son exactas de todos modos
    return _colocar(
        TipoPoligono.REGULAR,
        [(reducir(radio * coseno(d)), reducir(radio * seno(d))) for d in direcciones], sitio,
        (lado,) * lados, (Rational(180 * (lados - 2), lados),) * lados, reducir(area))


def _paralelogramo(
    tipo: TipoPoligono, uno: Expr, otro: Expr, angulo: Expr, sitio: Sitio
) -> Poligono:
    x, y = reducir(otro * coseno(angulo)), reducir(otro * seno(angulo))
    return _colocar(
        tipo, [(CERO, CERO), (uno, CERO), (reducir(uno + x), y), (x, y)], sitio,
        (uno, otro) * 2, (angulo, reducir(180 - angulo)) * 2, reducir(uno * y))


def _angulo(grados: Numero) -> Expr:
    angulo = positivo(grados, M_("Ángulo"))
    if float(angulo) >= 180 - TOLERANCIA:
        raise ErrorGeometria(M_("Ángulo: debe ser menor que 180 grados"))
    return angulo


def _colocar(
    tipo: TipoPoligono, locales: Sequence[Vector], sitio: Sitio, lados: tuple[Expr, ...] = (),
    angulos: tuple[Expr, ...] = (), area: Expr | None = None,
) -> Poligono:
    """Lleva el polígono a su sitio. Las medidas se toman antes, para que sigan exactas."""
    nombres = list(sitio.nombres) or [""] * len(locales)
    if len(nombres) != len(locales):
        raise ErrorGeometria(M_(
            "Hay {nombres} nombres para {vertices} vértices",
            nombres=len(nombres), vertices=len(locales)))
    base = Poligono(tipo, tuple(Punto(x, y) for x, y in locales), lados, angulos, area)
    giro = leer(sitio.giro, M_("Giro"))
    origen = sitio.punto
    vertices = []
    for local, nombre in zip(locales, nombres):
        x, y = girar(local, giro)
        vertices.append(Punto(origen.x + x, origen.y + y, nombre))
    return replace(base, vertices=tuple(vertices))
