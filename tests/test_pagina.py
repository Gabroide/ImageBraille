import pytest

from imabraille.nucleo.pagina import Pagina, PaginaNoValida


@pytest.mark.parametrize(
    ("distancia", "columnas", "filas"),
    [(1.6, 116, 172), (2.0, 94, 136), (2.5, 74, 108)],
)
def test_malla_a4_vertical(distancia: float, columnas: int, filas: int) -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
    assert (pagina.columnas, pagina.filas) == (columnas, filas)


def test_ch_lp_a4_vertical() -> None:
    pagina = Pagina.desde_formato("A4")
    assert pagina.caracteres_por_linea == 32
    assert pagina.lineas_por_pagina == 28


def test_a3_horizontal_rechazado_por_ancho() -> None:
    with pytest.raises(PaginaNoValida, match="Ancho"):
        Pagina.desde_formato("A3", horizontal=True)


def test_a3_vertical_y_a4_horizontal_admitidos() -> None:
    assert Pagina.desde_formato("A3").ancho_mm == 297.0
    a4h = Pagina.desde_formato("A4", horizontal=True)
    assert (a4h.ancho_mm, a4h.alto_mm) == (297.0, 210.0)


@pytest.mark.parametrize(
    "argumentos",
    [
        {"ancho_mm": 129.9, "alto_mm": 200.0},
        {"ancho_mm": 200.0, "alto_mm": 119.0},
        {"ancho_mm": 200.0, "alto_mm": 591.0},
        {"ancho_mm": 200.0, "alto_mm": 200.0, "distancia_mm": 3.0},
        {"ancho_mm": 200.0, "alto_mm": 200.0, "margen_izquierdo_mm": -1.0},
        {"ancho_mm": 200.0, "alto_mm": 200.0, "margen_izquierdo_mm": 198.0},
    ],
)
def test_personalizada_rechazada(argumentos: dict) -> None:
    with pytest.raises(PaginaNoValida):
        Pagina(**argumentos)


def test_personalizada_con_margenes_distintos() -> None:
    pagina = Pagina(150.0, 150.0, 2.5, 5.0, 15.0, 0.0, 20.0)
    assert pagina.ancho_util_mm == 130.0
    assert pagina.alto_util_mm == 130.0
    assert pagina.columnas == 50
    assert pagina.filas == 48


def test_pagina_inmutable() -> None:
    pagina = Pagina.desde_formato("A4")
    with pytest.raises(AttributeError):
        pagina.ancho_mm = 100.0  # type: ignore[misc]


def test_formato_desconocido() -> None:
    with pytest.raises(PaginaNoValida):
        Pagina.desde_formato("Carta")
