"""Prueba física de las tramas: un cuadrado con cada una y dos regiones vecinas."""

import numpy as np

from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region, Trama
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO, crear_texturas

LADO_MM = 30.0
SEPARACION_MM = 15.0
INICIO_MM = 10.0
POR_FILA = 3
# Las dos vecinas, debajo de los cuadrados, comparten un lado.
ANCHO_VECINA_MM, ALTO_VECINA_MM = 50.0, 60.0


def prueba_tramas(pagina: Pagina) -> MallaPuntos:
    """Dos filas de tres cuadrados, en el orden del catálogo, y dos rectángulos pegados.

    Los rectángulos llevan las dos primeras tramas de la asignación automática.
    """
    paso = LADO_MM + SEPARACION_MM
    regiones = [
        _rectangulo(
            INICIO_MM + n % POR_FILA * paso, INICIO_MM + n // POR_FILA * paso, LADO_MM, LADO_MM, trama)
        for n, trama in enumerate(Trama)]
    y = INICIO_MM + 2 * paso
    regiones += [
        _rectangulo(INICIO_MM + n * ANCHO_VECINA_MM, y, ANCHO_VECINA_MM, ALTO_VECINA_MM, trama)
        for n, trama in enumerate(ORDEN_AUTOMATICO[:2])]
    malla = MallaPuntos(pagina)
    for region in regiones:
        malla = malla.con_puntos(recorrido_de_mm(np.array(region.exterior), malla, cerrada=True))
    return malla.con_puntos(crear_texturas(regiones, malla).puntos)


def _rectangulo(x: float, y: float, ancho: float, alto: float, trama: Trama) -> Region:
    exterior = ((x, y), (x + ancho, y), (x + ancho, y + alto), (x, y + alto))
    return Region(f"{x:g},{y:g}", exterior, trama=trama, origen=OrigenRegion.GRAFICA)
