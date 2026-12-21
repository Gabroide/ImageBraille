"""Prueba física de los estilos de línea: tres funciones, una asíntota y una región."""

import numpy as np

from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.funciones.cortes import hallar_cortes
from imabraille.nucleo.funciones.estilos import PATRON_ASINTOTA, aplicar_patron
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Tramo
from imabraille.nucleo.funciones.regiones import region_entre_cortes
from imabraille.nucleo.funciones.ventana import crear_ventana
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Trama

# Recta, parábola y senoide, en el orden de los estilos.
EXPRESIONES = ("x/2+3", "x^2/2-3", "2cos(x)")
VENTANA = (-6.0, 6.0, -5.0, 7.0)
X_ASINTOTA = -4.0
TRAMA = Trama.HORIZONTAL


def prueba_estilos(pagina: Pagina) -> MallaPuntos:
    """Las tres funciones con sus claves, la región entre las dos primeras y la asíntota.

    Ninguna de las tres tiene asíntotas: se añade una recta vertical con su patrón.
    """
    modelo = Grafica.de(*(Funcion((Tramo(interpretar(e)),)) for e in EXPRESIONES))
    estudios = [estudiar(c.funcion) for c in modelo.curvas]
    region = region_entre_cortes(hallar_cortes(modelo)[0], 0, TRAMA)
    grafica = dibujar(
        modelo, estudios, crear_ventana(*VENTANA, pagina), OpcionesGrafica(), pagina, [region])
    malla = grafica.malla
    recta = grafica.escala.a_mm(np.full(2, X_ASINTOTA), np.array(VENTANA[2:]))
    ocupado = malla.matriz.copy()
    for fila, columna in aplicar_patron(recorrido_de_mm(recta, malla), PATRON_ASINTOTA):
        if not ocupado[max(fila - 1, 0):fila + 2, columna - 1:columna + 2].any():
            malla.poner(fila, columna)
    return malla
