"""Una línea por elemento, para la lista del asistente."""

from collections.abc import Callable, Sequence

from sympy import Expr

from imabraille.i18n import CASTELLANO, Contenido
from imabraille.nucleo.funciones.descripcion import (
    describir_decimal, describir_expresion, enumerar,
)
from imabraille.nucleo.funciones.numeros import escribir_aproximado, escribir_exacto
from imabraille.nucleo.funciones.textos import Escritura

from .elementos import (
    Angulo, Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, Rotulo, TipoConica,
    TipoPoligono,
)
from .exactos import a_valor, es_cero
from .informe import frases_marcas
from .propiedades import nombre_vertice
from .textos import nombrar_todos

_CON_ANGULO = (TipoPoligono.ROMBO, TipoPoligono.PARALELOGRAMO)


def textos_elementos(
    elementos: Sequence[Elemento], escritura: Escritura = Escritura.PALABRAS,
    idioma: Contenido = CASTELLANO,
) -> list[str]:
    """«Triángulo ABC: lados 3, 4 y 5; rectángulo en C; trama rayado horizontal»."""
    nombres = nombrar_todos(elementos, idioma)
    return [
        f"{nombre[0].upper()}{nombre[1:]}: {'; '.join(_datos(e, escritura, idioma))}"
        for e, nombre in zip(elementos, nombres)]


def _numero(numero: Expr, escritura: Escritura, idioma: Contenido) -> str:
    """Corto: «2,5», «√2» o «raíz cuadrada de 2», y solo el aproximado si no hay exacto."""
    valor = a_valor(numero)
    exacto = None if valor.exacto is None else escribir_exacto(valor.exacto)
    decimal = valor.exacto is not None and valor.exacto.is_Rational and (
        (valor.exacto * 1000).is_Integer)
    if escritura is Escritura.SIGNOS:
        return escribir_aproximado(valor.aproximado) if decimal or exacto is None else exacto
    if decimal or exacto is None:
        return describir_decimal(valor.aproximado, idioma)
    return describir_expresion(valor.exacto, idioma)


def _datos(e: Elemento, escritura: Escritura, idioma: Contenido) -> list[str]:
    def n(numero: Expr) -> str:
        return _numero(numero, escritura, idioma)

    def lugar(punto: Punto) -> str:
        return punto.nombre or f"x {n(punto.x)}, y {n(punto.y)}"

    if isinstance(e, Punto | Rotulo):
        return [f"x {n(e.x)}, y {n(e.y)}"]
    if isinstance(e, Angulo):
        grados = idioma.t("{grados} grados").format(grados=n(e.grados))
        return [grados, *([idioma.t("con sus lados")] if e.con_lados else [])]
    if isinstance(e, Lineal):
        datos = (
            [idioma.t("longitud {v}").format(v=n(e.largo))] if not e.infinita
            else [idioma.t("por {uno} y por {otro}").format(
                uno=lugar(e.inicio), otro=lugar(e.fin))])
    elif isinstance(e, Poligono):
        datos = _de_poligono(e, n, idioma)
    elif isinstance(e, Conica) and e.tipo is TipoConica.PARABOLA:
        datos = [
            idioma.t("vértice en {lugar}").format(lugar=lugar(e.centro)),
            idioma.t("distancia al foco {v}").format(v=n(e.semieje_a)),
            idioma.t("giro {grados} grados").format(grados=n(e.giro))]
    else:
        # Si no tiene nombre propio, el del centro ya está en el suyo.
        datos = [] if e.centro.nombre and not e.nombre else [
            idioma.t("centro en {lugar}").format(lugar=lugar(e.centro))]
        if isinstance(e, Elipse | Conica):
            datos.append(idioma.t("semiejes {uno} y {otro}").format(
                uno=n(e.semieje_a), otro=n(e.semieje_b)))
            if not es_cero(e.giro):
                datos.append(idioma.t("giro {grados} grados").format(grados=n(e.giro)))
        elif isinstance(e, Circular):
            datos.append(idioma.t("radio {v}").format(v=n(e.radio)))
            if e.abierto:
                datos.append(idioma.t("de {desde} a {hasta} grados").format(
                    desde=n(e.inicio), hasta=n(e.fin)))
    datos += [f"{frase[0].lower()}{frase[1:]}".rstrip(".") for frase in frases_marcas(e, idioma)]
    if isinstance(e, Poligono | Circular | Elipse) and e.trama:
        datos.append(idioma.t("trama {trama}").format(trama=idioma.t(e.trama.value)))
    return datos


def _de_poligono(p: Poligono, n: Callable[[Expr], str], idioma: Contenido) -> list[str]:
    lados = list(p.lados)
    if p.tipo is TipoPoligono.TRIANGULO:  # a, b y c, cada uno opuesto a su vértice
        lados = lados[1:] + lados[:1]
    if all(es_cero(lado - lados[0], float(lados[0])) for lado in lados):
        datos = [idioma.t("lado {v}").format(v=n(lados[0]))]
    else:
        if p.tipo in (TipoPoligono.RECTANGULO, TipoPoligono.PARALELOGRAMO):
            lados = lados[:2]
        datos = [idioma.t("lados {lados}").format(
            lados=enumerar([n(lado) for lado in lados], idioma))]
    if p.tipo in _CON_ANGULO:
        datos.append(idioma.t("ángulo {vertice} de {grados} grados").format(
            vertice=nombre_vertice(p, 0), grados=n(p.angulos[0])))
    if p.tipo is TipoPoligono.TRIANGULO:
        datos += [
            idioma.t("rectángulo en {vertice}").format(vertice=nombre_vertice(p, i))
            for i, angulo in enumerate(p.angulos)
            if es_cero(angulo - 90, 90)]
    return datos
