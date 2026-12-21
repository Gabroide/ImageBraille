"""Prueba física de las claves braille dentro del gráfico."""

from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.rotulos.claves import LETRAS

BORDE = 4
LETRAS_POR_FILA = 9
ENTRE_LETRAS = 8
FILAS_LETRAS = (4, 14, 24)
CLAVES_DOBLES = ("aa", "ab", "ak", "ba", "bz")
FILA_DOBLES, ENTRE_DOBLES = 40, 14
# Dos líneas con cuatro filas vacías: la clave no cabe entre ellas y la guía sí.
FILAS_PASILLO, LARGO_PASILLO = (56, 61), 13
COLUMNA_PASILLO = 20
FILA_LINEA, COLUMNA_JUNTO = 76, 20


def prueba_claves(pagina: Pagina) -> MallaPuntos:
    """De arriba abajo: abecedario, claves dobles, clave con guía y clave junto a una línea.

    La guía sale del hueco que hay entre dos líneas cortas. La última clave está debajo de
    una línea larga, con una sola fila vacía entre las dos.
    """
    malla = MallaPuntos(pagina)
    for fila in FILAS_PASILLO:
        for columna in range(COLUMNA_PASILLO, COLUMNA_PASILLO + LARGO_PASILLO):
            malla.poner(fila, columna)
    for columna in range(BORDE, malla.columnas - BORDE):
        malla.poner(FILA_LINEA, columna)
    claves = [
        ClaveGrafica(
            letra, FILAS_LETRAS[n // LETRAS_POR_FILA], BORDE + n % LETRAS_POR_FILA * ENTRE_LETRAS)
        for n, letra in enumerate(LETRAS)]
    claves += [
        ClaveGrafica(texto, FILA_DOBLES, BORDE + 2 + n * ENTRE_DOBLES)
        for n, texto in enumerate(CLAVES_DOBLES)]
    claves.append(ClaveGrafica("r", FILAS_PASILLO[0] + 2, COLUMNA_PASILLO + LARGO_PASILLO // 2))
    claves.append(ClaveGrafica("m", FILA_LINEA + 3, COLUMNA_JUNTO))
    return dibujar_claves(malla, claves).malla
