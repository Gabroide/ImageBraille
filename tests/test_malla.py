import pytest

from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina


def _malla(distancia: float = 2.0) -> MallaPuntos:
    return MallaPuntos(Pagina.desde_formato("A4", distancia_mm=distancia))


def test_dimensiones_de_la_pagina() -> None:
    malla = _malla()
    assert (malla.filas, malla.columnas) == (136, 94)
    assert malla.contar() == 0


def test_poner_quitar_y_contar() -> None:
    malla = _malla()
    malla.poner(3, 5)
    malla.poner(3, 5)
    malla.poner(0, 93)
    assert malla.tiene(3, 5)
    assert malla.contar() == 2
    malla.quitar(3, 5)
    assert not malla.tiene(3, 5)
    assert malla.contar() == 1


@pytest.mark.parametrize(("fila", "columna"), [(-1, 0), (0, -1), (136, 0), (0, 94)])
def test_fuera_de_la_malla(fila: int, columna: int) -> None:
    with pytest.raises(IndexError):
        _malla().poner(fila, columna)


def test_matriz_solo_lectura() -> None:
    malla = _malla()
    with pytest.raises(ValueError):
        malla.matriz[0, 0] = True


@pytest.mark.parametrize("distancia", [1.6, 2.0, 2.5])
def test_ida_y_vuelta_mm_punto(distancia: float) -> None:
    malla = _malla(distancia)
    for fila, columna in [(0, 0), (7, 3), (malla.filas - 1, malla.columnas - 1)]:
        x, y = malla.punto_a_mm(fila, columna)
        assert malla.mm_a_punto(x, y) == (fila, columna)


def test_mm_a_punto_redondea_y_rechaza_fuera() -> None:
    malla = _malla(1.6)
    assert malla.punto_a_mm(3, 2) == (3.2, 4.8)
    assert malla.mm_a_punto(3.9, 3.9) == (2, 2)
    assert malla.mm_a_punto(4.0, 0.7) == (0, 3)
    assert malla.mm_a_punto(-0.9, 0.0) is None
    assert malla.mm_a_punto(0.0, 1000.0) is None


def test_texto_braille() -> None:
    malla = _malla()
    for fila, columna in [(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1)]:
        malla.poner(fila, columna)
    malla.poner(4, 3)
    lineas = malla.a_texto_braille().split("\n")
    assert len(lineas) == 34
    assert all(len(linea) == 47 for linea in lineas)
    assert lineas[0][0] == "\u28ff"
    assert lineas[0][1] == "\u2800"
    assert lineas[1][1] == "\u2808"
