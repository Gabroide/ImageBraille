"""Malla gráfica dibujada con celdas de texto de 6 puntos, para BRF y BRA.

Los puntos de texto (TD0, LS50) no están a distancias iguales: 2,5 y 3,5 mm en
horizontal; 2,5, 2,5 y 5 mm en vertical. Un punto de texto a menos de media
distancia gráfica de un punto de la malla se activa siempre. Los demás puntos de
la malla van a su punto de texto más cercano para que las líneas no se corten.
"""

import numpy as np

from imabraille.nucleo.documento_braille import PaginaTexto
from imabraille.nucleo.malla import MallaPuntos

# Medidas en centésimas de mm: posición de los puntos en la celda y paso de celda.
COLUMNAS_CELDA, PASO_HORIZONTAL = (0, 250), 600
FILAS_CELDA, PASO_VERTICAL = (0, 250, 500), 1000
# Peso de cada punto de la celda (3 filas × 2 columnas).
_PESOS = np.array([[1, 8], [2, 16], [4, 32]])


def malla_a_texto(malla: MallaPuntos) -> PaginaTexto:
    """Página de texto, de CH × LP como máximo, con el dibujo de la malla."""
    pagina = malla.pagina
    ancho, alto = pagina.caracteres_por_linea, pagina.lineas_por_pagina
    columnas_texto = _posiciones(ancho, PASO_HORIZONTAL, COLUMNAS_CELDA)
    filas_texto = _posiciones(alto, PASO_VERTICAL, FILAS_CELDA)
    paso = round(pagina.distancia_mm * 100)
    filas, columnas = np.nonzero(malla.matriz)
    fila_texto, lejos_y = _mas_cercano(filas * paso, filas_texto)
    columna_texto, lejos_x = _mas_cercano(columnas * paso, columnas_texto)

    puntos = np.zeros((filas_texto.size, columnas_texto.size), dtype=bool)
    puntos[fila_texto, columna_texto] = True
    cerca = 4 * (lejos_x**2 + lejos_y**2) < paso**2
    directos = np.zeros_like(puntos)
    directos[fila_texto[cerca], columna_texto[cerca]] = True
    _quitar_esquinas(puntos, directos)

    celdas = puntos.reshape(alto, len(FILAS_CELDA), ancho, len(COLUMNAS_CELDA))
    return PaginaTexto.desde_lineas(np.einsum("aibj,ij->ab", celdas, _PESOS).tolist())


def _posiciones(celdas: int, paso: int, en_celda: tuple[int, ...]) -> np.ndarray:
    return (np.arange(celdas)[:, None] * paso + np.array(en_celda)).ravel()


def _mas_cercano(valores: np.ndarray, posiciones: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Índice de la posición más cercana a cada valor y distancia hasta ella."""
    distancias = np.abs(valores[:, None] - posiciones[None, :])
    indices = distancias.argmin(axis=1)
    return indices, distancias[np.arange(valores.size), indices]


def _quitar_esquinas(puntos: np.ndarray, directos: np.ndarray) -> None:
    """Quita los puntos añadidos cuyos dos únicos vecinos ya se tocan entre sí."""
    for fila, columna in np.argwhere(puntos & ~directos):
        f0, c0 = max(fila - 1, 0), max(columna - 1, 0)
        vecinos = np.argwhere(puntos[f0 : fila + 2, c0 : columna + 2]) + (f0, c0)
        vecinos = vecinos[(vecinos != (fila, columna)).any(axis=1)]
        if len(vecinos) == 2 and np.abs(vecinos[0] - vecinos[1]).max() <= 1:
            puntos[fila, columna] = False
