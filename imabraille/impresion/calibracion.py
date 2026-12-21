"""Página de calibración: marco, F grande y reglas con marca cada 10 puntos.

- Marco en la primera y la última fila y columna: muestra cortes u hojas de más.
- F grande: si se lee al revés o en espejo, la página sale girada o reflejada.
- Reglas: una horizontal y otra vertical con una marca cada 10 puntos para
  medir la distancia real entre puntos.
"""

from imabraille.i18n import _
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PASO_MARCAS = 10
LARGO_MARCA = 3
POSICION_REGLA = 8
MINIMO_PUNTOS = 40


def pagina_marco(pagina: Pagina) -> MallaPuntos:
    """Malla con el marco y la F, sin reglas."""
    if pagina.filas < MINIMO_PUNTOS or pagina.columnas < MINIMO_PUNTOS:
        raise ValueError(
            _("La página es demasiado pequeña para el marco y la F: hacen falta "
              "{n} filas y {n} columnas de puntos.").format(n=MINIMO_PUNTOS)
        )
    malla = MallaPuntos(pagina)
    ultima_fila, ultima_columna = malla.filas - 1, malla.columnas - 1
    _linea_horizontal(malla, 0, 0, ultima_columna)
    _linea_horizontal(malla, ultima_fila, 0, ultima_columna)
    _linea_vertical(malla, 0, 0, ultima_fila)
    _linea_vertical(malla, ultima_columna, 0, ultima_fila)
    _dibujar_f(malla)
    return malla


def pagina_calibracion(pagina: Pagina) -> MallaPuntos:
    """Malla con el dibujo de calibración para la página."""
    malla = pagina_marco(pagina)
    ultima_fila, ultima_columna = malla.filas - 1, malla.columnas - 1

    # Regla horizontal con marcas hacia abajo en las columnas múltiplo de 10.
    _linea_horizontal(malla, POSICION_REGLA, 0, ultima_columna)
    for columna in range(0, malla.columnas, PASO_MARCAS):
        _linea_vertical(malla, columna, POSICION_REGLA, POSICION_REGLA + LARGO_MARCA)

    # Regla vertical con marcas hacia la derecha en las filas múltiplo de 10.
    _linea_vertical(malla, POSICION_REGLA, 0, ultima_fila)
    for fila in range(0, malla.filas, PASO_MARCAS):
        _linea_horizontal(malla, fila, POSICION_REGLA, POSICION_REGLA + LARGO_MARCA)
    return malla


def _dibujar_f(malla: MallaPuntos) -> None:
    """F en la zona libre bajo las reglas, con trazos de dos puntos de grosor."""
    margen = POSICION_REGLA + LARGO_MARCA + 5
    arriba, izquierda = margen, margen
    alto = malla.filas - 1 - 5 - arriba
    ancho = min(malla.columnas - 1 - 5 - izquierda, alto * 2 // 3)
    abajo = arriba + alto
    for grosor in range(2):
        _linea_vertical(malla, izquierda + grosor, arriba, abajo)
        _linea_horizontal(malla, arriba + grosor, izquierda, izquierda + ancho)
        _linea_horizontal(malla, arriba + alto // 2 + grosor, izquierda, izquierda + ancho * 2 // 3)


def _linea_horizontal(malla: MallaPuntos, fila: int, desde: int, hasta: int) -> None:
    for columna in range(desde, hasta + 1):
        malla.poner(fila, columna)


def _linea_vertical(malla: MallaPuntos, columna: int, desde: int, hasta: int) -> None:
    for fila in range(desde, hasta + 1):
        malla.poner(fila, columna)
