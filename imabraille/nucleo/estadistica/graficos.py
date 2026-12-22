"""Gráfico estadístico táctil: de los datos y el tipo elegido a la malla."""

from dataclasses import dataclass, replace
from enum import Enum

import numpy as np

from imabraille.i18n import M_, N_
from imabraille.nucleo.claves_graficas import ClaveGrafica
from imabraille.nucleo.funciones.simbolos import Posicion
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Region
from imabraille.nucleo.regiones.tramas import enumerar

from .barras import dibujar_barras, dibujar_histograma
from .datos import Datos
from .lienzo import EjeNumerico, Lienzo, NoDibujable
from .puntos import dibujar_dispersion, dibujar_lineas
from .resumen import Intervalos, agrupar_en_intervalos, contar_categorias
from .sectores import OTROS, agrupar, dibujar_sectores, para_agrupar, sin_ceros


class TipoGrafico(Enum):
    """Tipos de gráfico, con su nombre para el usuario."""

    BARRAS = N_("barras verticales")
    BARRAS_HORIZONTALES = N_("barras horizontales")
    HISTOGRAMA = N_("histograma")
    SECTORES = N_("sectores")
    LINEAS = N_("líneas")
    DISPERSION = N_("dispersión")


# Solo dibujan la primera serie.
DE_UNA_SERIE = (TipoGrafico.HISTOGRAMA, TipoGrafico.SECTORES, TipoGrafico.DISPERSION)


@dataclass(frozen=True)
class OpcionesGrafico:
    """Qué se dibuja.

    Los intervalos son los del histograma: su número, su ancho o, sin ninguno, los de Sturges.
    `agrupar_otros` reúne en «Otros» los sectores pequeños o que no caben.
    """

    tipo: TipoGrafico
    intervalos: int | None = None
    ancho_intervalo: float | None = None
    agrupar_otros: bool = False


@dataclass(frozen=True)
class GraficoTactil:
    """Dibujo de los datos, con lo necesario para explicarlo.

    Si no se puede dibujar, `malla` es None y el último aviso dice por qué. `dibujados` son
    los datos que representa el dibujo: con las categorías contadas, sin ceros o con «Otros».
    Las claves siguen el orden de sus categorías y, en las líneas, después el de sus series.
    `polilineas` están en mm de la malla y `simbolos`, en filas y columnas. `para_otros` son
    las categorías que conviene reunir y `en_otros`, las ya reunidas. `origen` dice de qué es cada punto.
    """

    datos: Datos
    opciones: OpcionesGrafico
    pagina: Pagina
    dibujados: Datos
    malla: MallaPuntos | None
    polilineas: tuple[np.ndarray, ...]
    regiones: tuple[Region, ...]
    simbolos: tuple[Posicion, ...]
    claves: tuple[ClaveGrafica, ...]
    ejes: tuple[EjeNumerico, ...]
    intervalos: Intervalos | None
    para_otros: tuple[str, ...]
    en_otros: tuple[str, ...]
    avisos: tuple[str, ...]
    origen: MapaOrigen = MapaOrigen()


def dibujar_grafico(datos: Datos, opciones: OpcionesGrafico, pagina: Pagina) -> GraficoTactil:
    """Lanza `ErrorEstadistica` si los intervalos elegidos no son válidos."""
    tipo = opciones.tipo
    vacio = GraficoTactil(
        datos, opciones, pagina, datos, None, (), (), (), (), (), None, (), (), ())
    try:
        lienzo = Lienzo(pagina)
    except NoDibujable as aviso:
        return replace(vacio, avisos=(str(aviso),))
    if tipo in DE_UNA_SERIE and len(datos.series) > 1:
        nombre = datos.series[0].nombre
        lienzo.avisos.append(
            M_("Este gráfico solo representa la primera serie, {nombre}.", nombre=nombre)
            if nombre else M_("Este gráfico solo representa la primera serie."))
        datos = replace(datos, series=datos.series[:1])
    grafico = replace(vacio, dibujados=datos)
    try:
        grafico = _preparar(lienzo, grafico)
        _dibujar(lienzo, grafico)
    except NoDibujable as aviso:
        return replace(grafico, avisos=(*lienzo.avisos, str(aviso)))
    return replace(
        grafico, malla=lienzo.malla, polilineas=tuple(lienzo.polilineas),
        regiones=tuple(lienzo.regiones), simbolos=tuple(lienzo.simbolos),
        claves=tuple(lienzo.claves), ejes=tuple(lienzo.ejes), avisos=tuple(lienzo.avisos),
        origen=lienzo.registro.mapa(lienzo.malla))


def _preparar(lienzo: Lienzo, grafico: GraficoTactil) -> GraficoTactil:
    """Calcula los intervalos o las categorías que se dibujan."""
    opciones, datos = grafico.opciones, grafico.dibujados
    if opciones.tipo is TipoGrafico.DISPERSION:
        return grafico
    if opciones.tipo is TipoGrafico.HISTOGRAMA:
        if not datos.series:
            raise NoDibujable(M_("Un histograma necesita números. Para contar textos, use barras."))
        return replace(grafico, intervalos=agrupar_en_intervalos(
            datos.series[0].valores, opciones.intervalos, opciones.ancho_intervalo))
    if not datos.series:
        datos = contar_categorias(datos)
    elif not datos.categorias:
        numeros = range(1, len(datos.series[0].valores) + 1)
        datos = replace(datos, categorias=tuple(map(str, numeros)))
    if opciones.tipo is not TipoGrafico.SECTORES:
        return replace(grafico, dibujados=datos)
    datos, omitidas = sin_ceros(datos)
    if omitidas:
        lienzo.avisos.append(M_(
            "No tienen sector, porque valen 0: {categorias}.", categorias=enumerar(omitidas)))
    posiciones = para_agrupar(datos.series[0].valores)
    nombres = tuple(datos.categorias[i] for i in posiciones)
    if not nombres:
        return replace(grafico, dibujados=datos)
    if opciones.agrupar_otros:
        return replace(grafico, dibujados=agrupar(datos, posiciones), en_otros=nombres)
    lienzo.avisos.append(M_(
        "Sectores pequeños o de más, que puede reunir en «{otros}»: {nombres}.",
        otros=M_(OTROS), nombres=enumerar(nombres)))
    return replace(grafico, dibujados=datos, para_otros=nombres)


def _dibujar(lienzo: Lienzo, grafico: GraficoTactil) -> None:
    tipo, datos = grafico.opciones.tipo, grafico.dibujados
    contados = not grafico.datos.series  # frecuencias: el eje no lleva marcas con decimales
    if tipo is TipoGrafico.DISPERSION:
        dibujar_dispersion(lienzo, datos)
    elif tipo is TipoGrafico.HISTOGRAMA:
        dibujar_histograma(lienzo, grafico.intervalos)
    elif tipo is TipoGrafico.SECTORES:
        dibujar_sectores(lienzo, datos)
    elif tipo is TipoGrafico.LINEAS:
        dibujar_lineas(lienzo, datos, contados)
    else:
        dibujar_barras(lienzo, datos, tipo is TipoGrafico.BARRAS_HORIZONTALES, contados)
