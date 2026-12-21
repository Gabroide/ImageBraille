"""Cursor del editor: textos de los anuncios, salto al siguiente punto y entorno."""

import numpy as np
import pytest

from imabraille.nucleo.cursor import (
    anuncio_cambio,
    anuncio_posicion,
    anuncio_seleccion,
    entorno_3x3,
    lista_lineas,
    siguiente_punto,
)
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina


def matriz_con(puntos: list[tuple[int, int]], forma: tuple[int, int] = (10, 12)) -> np.ndarray:
    matriz = np.zeros(forma, dtype=bool)
    for fila, columna in puntos:
        matriz[fila, columna] = True
    return matriz


def test_anuncio_posicion() -> None:
    assert anuncio_posicion(19, 14, True, [12]) == "Fila 20, columna 15, punto, línea 12"
    assert anuncio_posicion(0, 0, False, [3]) == "Fila 1, columna 1, vacío"
    assert anuncio_posicion(2, 3, True, [5, 3]) == "Fila 3, columna 4, punto, líneas 3 y 5"
    assert anuncio_posicion(2, 3, True) == "Fila 3, columna 4, punto"
    assert anuncio_posicion(2, 3, True, [], anadido=True) == "Fila 3, columna 4, punto añadido a mano"

    assert anuncio_posicion(19, 14, True, [12], breve=True) == "20, 15, punto"
    assert anuncio_posicion(0, 0, False, breve=True) == "1, 1, vacío"


def test_lista_lineas() -> None:
    assert lista_lineas([]) == ""
    assert lista_lineas([7, 1, 4]) == "líneas 1, 4 y 7"


def test_anuncio_cambio() -> None:
    assert anuncio_cambio(10, 10) == "Ningún punto cambiado"
    assert anuncio_cambio(10, 9) == "1 punto borrado"
    assert anuncio_cambio(10, 3) == "7 puntos borrados"
    assert anuncio_cambio(3, 5) == "2 puntos añadidos"


def test_anuncio_seleccion() -> None:
    matriz = matriz_con([(1, 1), (2, 2), (5, 5)])
    assert anuncio_seleccion(matriz, (3, 3), (0, 0)) == "Selección de 4 filas por 4 columnas, 2 puntos"
    assert anuncio_seleccion(matriz, (5, 5), (5, 5)) == "Selección de 1 fila por 1 columna, 1 punto"


def test_siguiente_punto_en_la_fila_y_en_las_siguientes() -> None:
    matriz = matriz_con([(2, 3), (2, 8), (4, 1), (0, 11)])
    assert siguiente_punto(matriz, 2, 0, 0, 1) == (2, 3)
    assert siguiente_punto(matriz, 2, 3, 0, 1) == (2, 8)
    assert siguiente_punto(matriz, 2, 8, 0, 1) == (4, 1)  # sigue en la fila siguiente
    assert siguiente_punto(matriz, 4, 1, 0, 1) is None
    assert siguiente_punto(matriz, 2, 3, 0, -1) == (0, 11)  # fila anterior, desde el final
    assert siguiente_punto(matriz, 0, 11, 0, -1) is None


def test_siguiente_punto_en_la_columna_y_en_las_siguientes() -> None:
    matriz = matriz_con([(1, 3), (7, 3), (0, 5), (9, 0)])
    assert siguiente_punto(matriz, 0, 3, 1, 0) == (1, 3)
    assert siguiente_punto(matriz, 1, 3, 1, 0) == (7, 3)
    assert siguiente_punto(matriz, 7, 3, 1, 0) == (0, 5)
    assert siguiente_punto(matriz, 1, 3, -1, 0) == (9, 0)
    assert siguiente_punto(matriz, 0, 5, 1, 0) is None


def test_siguiente_punto_dir_no_valida() -> None:
    with pytest.raises(ValueError):
        siguiente_punto(matriz_con([]), 0, 0, 1, 1)


def test_entorno_3x3() -> None:
    matriz = matriz_con([(4, 4), (3, 5), (5, 3)])
    assert entorno_3x3(matriz, 4, 4) == (
        "Arriba: vacío, vacío, punto. Centro: vacío, punto, vacío. Abajo: punto, vacío, vacío."
    )
    assert entorno_3x3(matriz_con([(0, 1)]), 0, 0) == (
        "Arriba: fuera, fuera, fuera. Centro: fuera, vacío, punto. Abajo: fuera, vacío, vacío."
    )


def test_borrar_un_trazo_desde_un_punto_y_saltar_al_otro() -> None:
    """Lo que hace el teclado: Ctrl+flecha hasta el trazo, Ctrl+Supr lo borra entero."""
    pagina = Pagina.desde_formato("A4")
    generada = MallaPuntos(pagina)
    for columna in range(5, 15):
        generada.poner(5, columna)
    for fila in range(10, 20):
        generada.poner(fila, 30)
    capa = CapaEdicion()
    destino = siguiente_punto(generada.matriz, 5, 0, 0, 1)
    assert destino == (5, 5)
    capa.borrar_grupo(generada, *destino)
    visible = capa.aplicar(generada)
    assert visible.contar() == 10
    assert siguiente_punto(visible.matriz, 5, 0, 0, 1) == (10, 30)


def test_borrar_varios_es_un_paso() -> None:
    capa = CapaEdicion()
    capa.borrar_varios([(1, 1), (2, 2)])
    assert capa.borrados == {(1, 1), (2, 2)}
    capa.deshacer()
    assert not capa.borrados
