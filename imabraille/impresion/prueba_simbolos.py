"""Prueba física de los símbolos de las gráficas."""

import math

import numpy as np

from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.funciones.estilos import PATRON_ASINTOTA, aplicar_patron
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, colocar, poner_eje
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

BORDE = 6
FILAS_SIMBOLOS = (6, 18, 30)
ENTRE_SIMBOLOS = 14
FILA_ASINTOTA = 44
FILA_EJE = 60
ENTRE_MARCAS = 6
FILA_CURVA, ALTO_CURVA = 92, 16


def prueba_simbolos(pagina: Pagina) -> MallaPuntos:
    """De arriba abajo: símbolos (una fila de cada uno), asíntota, eje con marcas y curva.

    Las filas de símbolos son incluido, excluido y notable. La curva empieza a la izquierda en
    un punto incluido y termina a la derecha en uno excluido.
    """
    malla = MallaPuntos(pagina)
    juego = JuegoSimbolos()
    ultima = malla.columnas - 1 - BORDE
    for fila, simbolo in zip(FILAS_SIMBOLOS, (juego.incluido, juego.excluido, juego.notable)):
        for columna in range(BORDE, ultima + 1, ENTRE_SIMBOLOS):
            colocar(malla, simbolo, fila, columna)
    asintota = [(FILA_ASINTOTA, c) for c in range(BORDE, ultima + 1)]
    for punto in aplicar_patron(asintota, PATRON_ASINTOTA):
        malla.poner(*punto)
    columnas = range(BORDE + ENTRE_MARCAS, ultima - 2, ENTRE_MARCAS)
    marcas = [(c, i % 5 == 0) for i, c in enumerate(columnas, 1)]
    poner_eje(malla, True, FILA_EJE, BORDE, ultima, marcas)

    vueltas = np.linspace(0, 2 * math.pi, 200)
    xs = np.linspace(BORDE, ultima, 200)
    ys = FILA_CURVA - ALTO_CURVA * np.sin(vueltas)
    curva = recorrido_de_mm(np.column_stack([xs, ys]) * pagina.distancia_mm, malla)
    for punto in curva:
        malla.poner(*punto)
    colocar(malla, juego.incluido, *curva[0])
    colocar(malla, juego.excluido, *curva[-1])
    return malla
