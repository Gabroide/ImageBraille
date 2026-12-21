"""Dibujo de las barras, simples o agrupadas, y del histograma."""

from collections.abc import Callable
from dataclasses import dataclass

from imabraille.i18n import M_
from imabraille.nucleo.funciones.simbolos import Posicion, poner_eje
from imabraille.nucleo.funciones.ventana import MARGEN
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO, enumerar

from .datos import Datos
from .lienzo import HUECO_CLAVES, INICIO, EjeNumerico, Lienzo, NoDibujable, eje_numerico
from .resumen import Intervalos

ANCHO_MIN, ANCHO_MAX = 3, 15  # puntos de una barra, con su contorno
ENTRE_BARRAS, ENTRE_GRUPOS = 2, 4  # puntos vacíos
ALTO_MIN = 2  # distancias entre la base y el final de una barra que se nota


@dataclass(frozen=True)
class Reparto:
    """Medidas en puntos: ancho de cada barra y vacíos entre categorías."""

    ancho: int
    hueco: int
    series: int

    @property
    def grupo(self) -> int:
        """Puntos que ocupan las barras de una categoría."""
        return self.series * self.ancho + (self.series - 1) * ENTRE_BARRAS

    def largo(self, categorias: int) -> int:
        """Puntos que ocupan todas."""
        return categorias * (self.grupo + self.hueco) - self.hueco


def repartir(categorias: int, series: int, disponible: int, ancho_clave: int) -> Reparto | None:
    """Las barras más anchas que caben, o None si no caben ni las más estrechas."""
    hueco = ENTRE_BARRAS if series == 1 else ENTRE_GRUPOS
    for ancho in range(ANCHO_MAX, ANCHO_MIN - 1, -1):
        grupo = Reparto(ancho, hueco, series).grupo
        # Dos claves seguidas también dejan 2 puntos entre ellas.
        reparto = Reparto(ancho, max(hueco, ancho_clave + ENTRE_BARRAS - grupo), series)
        if reparto.largo(categorias) <= disponible:
            return reparto
    return None


def disponibles(puntos: int) -> int:
    """Puntos para las barras en un sentido de la malla, sin el eje ni los márgenes."""
    return puntos - 2 * MARGEN - INICIO


def dibujar_barras(lienzo: Lienzo, datos: Datos, horizontales: bool, enteros: bool) -> None:
    """Una barra por categoría y serie, con su clave en el borde de la hoja."""
    malla = lienzo.malla
    cuantas, series = len(datos.categorias), len(datos.series)
    ancho_clave = lienzo.ancho_clave(cuantas)
    # Para lo que se mide a lo ancho de la hoja, una clave ocupa columnas; si no, sus 3 filas.
    a_lo_ancho, a_lo_alto = (disponibles(n) for n in (malla.columnas, malla.filas))
    reparto = repartir(
        cuantas, series, a_lo_alto if horizontales else a_lo_ancho,
        3 if horizontales else ancho_clave)
    if reparto is None:
        cabrian = not horizontales and repartir(cuantas, series, a_lo_alto, 3) is not None
        raise NoDibujable(
            M_("Hay demasiadas categorías para la página: {cuantas}. "
               "Use barras horizontales o agrupe categorías.", cuantas=cuantas) if cabrian else
            M_("Hay demasiadas categorías para la página: {cuantas}. "
               "Agrupe categorías o use un papel mayor.", cuantas=cuantas))
    valores = [v for s in datos.series for v in s.valores]
    menor, mayor = min(0.0, *valores), max(0.0, *valores)
    if horizontales:
        eje = eje_numerico(
            "x", menor, mayor, ancho_clave + HUECO_CLAVES, malla.columnas - 1 - MARGEN, enteros)
        posicion, inicio = malla.filas - 1 - MARGEN, MARGEN
    else:
        eje = eje_numerico("y", menor, mayor, lienzo.abajo, MARGEN, enteros)
        posicion, inicio = MARGEN, MARGEN + INICIO
    base = eje.lugar(0)
    lienzo.eje_de_valores(eje, posicion, base)
    poner_eje(
        malla, not horizontales, base, posicion, 0 if horizontales else malla.columnas - 1, ())

    def punto(lado: int, altura: int) -> Posicion:
        return (lado, altura) if horizontales else (altura, lado)

    centros: list[Posicion] = []
    regiones: list[Region] = []
    for i in range(cuantas):
        grupo = inicio + i * (reparto.grupo + reparto.hueco)
        centro = grupo + (reparto.grupo - 1) // 2
        centros.append(
            (centro, (ancho_clave - 1) // 2) if horizontales else (malla.filas - 2, centro))
        for j, serie in enumerate(datos.series):
            lado = grupo + j * (reparto.ancho + ENTRE_BARRAS)
            vertices = _barra(lienzo, eje, serie.valores[i], lado, reparto.ancho - 1, punto)
            if vertices and series > 1:
                regiones.append(Region(
                    f"barra-{i}-{j}", tuple(map(tuple, lienzo.a_mm(vertices[:-1]).tolist())),
                    nombre=serie.nombre, trama=ORDEN_AUTOMATICO[j], origen=OrigenRegion.GRAFICA))
    _avisar_sin_altura(lienzo, datos, eje)
    lienzo.poner_claves(centros)
    if lienzo.rellenar(regiones).pequenas:
        lienzo.avisos.append(M_(
            "En las barras estrechas o cortas no se nota la trama. Cada serie se reconoce por su "
            "lugar en el grupo."))


def dibujar_histograma(lienzo: Lienzo, intervalos: Intervalos) -> None:
    """Barras contiguas que comparten lado, con una marca en cada borde de intervalo."""
    malla = lienzo.malla
    cuantos = len(intervalos.cuentas)
    disponible = disponibles(malla.columnas) - 1
    ancho = min(disponible // cuantos, ANCHO_MAX)
    if ancho < ANCHO_MIN:
        raise NoDibujable(M_(
            "Hay demasiados intervalos para la página: {cuantos}. Caben {caben}: "
            "use menos intervalos o más anchos.", cuantos=cuantos, caben=disponible // ANCHO_MIN))
    eje = eje_numerico(
        "y", 0.0, float(max(intervalos.cuentas)), malla.filas - 1 - MARGEN, MARGEN, enteros=True)
    base, inicio = eje.lugar(0), MARGEN + INICIO
    lienzo.eje_de_valores(eje, MARGEN, base)
    poner_eje(
        malla, True, base, MARGEN, malla.columnas - 1,
        [(inicio + i * ancho, False) for i in range(cuantos + 1)])
    for i, cuenta in enumerate(intervalos.cuentas):
        _barra(lienzo, eje, cuenta, inicio + i * ancho, ancho, lambda lado, alto: (alto, lado))


def _barra(
    lienzo: Lienzo, eje: EjeNumerico, valor: float, lado: int, ancho: int,
    punto: Callable[[int, int], Posicion],
) -> list[Posicion] | None:
    """Contorno desde la base. Devuelve sus vértices, o None si no tiene altura."""
    base, fin = eje.lugar(0), eje.lugar(valor)
    if base == fin:
        return None
    vertices = [
        punto(lado, base), punto(lado, fin), punto(lado + ancho, fin), punto(lado + ancho, base),
        punto(lado, base)]
    lienzo.linea_quebrada(vertices)
    return vertices


def _avisar_sin_altura(lienzo: Lienzo, datos: Datos, eje: EjeNumerico) -> None:
    base = eje.lugar(0)
    bajas = [
        categoria + (f" ({serie.nombre})" if serie.nombre and len(datos.series) > 1 else "")
        for serie in datos.series for categoria, valor in zip(datos.categorias, serie.valores)
        if abs(eje.lugar(valor) - base) < ALTO_MIN]
    if bajas:
        lienzo.avisos.append(M_(
            "Barras que no se notan, porque su valor es 0 o muy pequeño: {barras}.",
            barras=enumerar(bajas)))
