"""Prueba física del papel microcapsulado: grosores, estilos, tramas, símbolos y un rótulo."""

import numpy as np

from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region, Trama
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo
from imabraille.nucleo.rotulos.claves import asignar_claves
from imabraille.nucleo.vectorial import TipoSimbolo, TipoTrazo, Vectores

GROSORES_MM = (0.5, 1.0, 2.0)
ROTULO = "prueba"
X0, X1 = 10.0, 170.0
Y_GROSORES, Y_ESTILOS, ENTRE_LINEAS = 10.0, 50.0, 12.0
Y_TRAMAS, LADO, ENTRE_CUADRADOS, POR_FILA = 105.0, 40.0, 50.0, 3
Y_SIMBOLOS, Y_ROTULO = 215.0, 240.0


def prueba_microcapsulado(pagina: Pagina) -> PaginaGrafica:
    """De arriba abajo, en el orden de los catálogos. Solo tiene geometría, sin puntos de la malla."""
    vectores = Vectores()
    for n, grosor in enumerate(GROSORES_MM):
        vectores.trazo(_horizontal(Y_GROSORES + n * ENTRE_LINEAS), grosor_mm=grosor)
    for n, tipo in enumerate(TipoTrazo):
        vectores.trazo(_horizontal(Y_ESTILOS + n * ENTRE_LINEAS), tipo=tipo)
    for n, trama in enumerate(Trama):
        x, y = X0 + n % POR_FILA * ENTRE_CUADRADOS, Y_TRAMAS + n // POR_FILA * ENTRE_CUADRADOS
        exterior = ((x, y), (x + LADO, y), (x + LADO, y + LADO), (x, y + LADO))
        vectores.trazo(np.array(exterior), cerrado=True)
        vectores.region(Region(trama.name, exterior, trama=trama, origen=OrigenRegion.GRAFICA))
    for n, tipo in enumerate(TipoSimbolo):
        vectores.simbolo((X0 + LADO / 2 + n * ENTRE_CUADRADOS, Y_SIMBOLOS), tipo)
    # Con este encaje, un píxel es un milímetro.
    rotulos = asignar_claves([Rotulo.crear(ROTULO, Rectangulo(70, int(Y_ROTULO) - 5, 40, 10))])
    vectores.clave(rotulos[0].rectangulo.centro, rotulos[0].clave)
    malla = MallaPuntos(pagina)
    return PaginaGrafica(
        malla, rotulos=rotulos, encaje=Encaje(1.0, 0.0, 0.0),
        origen=MapaOrigen(vectorial=vectores.vectorial(malla)))


def _horizontal(y: float) -> np.ndarray:
    return np.array([(X0, y), (X1, y)])
