"""Reparto de máscaras en líneas y páginas."""

import pytest

from imabraille.nucleo.braille.celdas import a_brf, desde_brf
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar


def _maquetar(*bloques: tuple[str, Estilo], ancho: int = 10, alto: int = 20) -> list[list[str]]:
    paginas = maquetar([Bloque(desde_brf(t), e) for t, e in bloques], ancho, alto)
    return [[a_brf(linea) for linea in pagina.lineas] for pagina in paginas]


def test_parrafo_corta_por_palabras_con_sangria() -> None:
    assert _maquetar(("UNO DOS TRES CUATRO", Estilo.PARRAFO)) == [["  UNO DOS", "TRES", "CUATRO"]]


def test_linea_exacta_no_se_corta() -> None:
    assert _maquetar(("ABCD EFGHI", Estilo.TITULO)) == [["ABCD EFGHI"]]


def test_palabra_larga_se_parte_con_guion() -> None:
    assert _maquetar(("UN ABCDEFGHIJKLMNOPQRSTU Z", Estilo.TITULO)) == [
        ["UN", "ABCDEFGHI-", "JKLMNOPQR-", "STU Z"]
    ]


def test_titulo_entre_lineas_en_blanco() -> None:
    assert _maquetar(
        ("A", Estilo.PARRAFO), ("B", Estilo.TITULO), ("C", Estilo.TITULO), ("D", Estilo.PARRAFO)
    ) == [["  A", "", "B", "", "C", "", "  D"]]


def test_titulo_no_deja_blanco_al_empezar_ni_al_acabar_la_pagina() -> None:
    assert _maquetar(("A", Estilo.TITULO)) == [["A"]]
    assert _maquetar(("A", Estilo.PARRAFO), ("B", Estilo.TITULO), ("C", Estilo.PARRAFO), alto=1) == [
        ["  A"], ["B"], ["  C"]
    ]


def test_lista_con_guion_y_sangria() -> None:
    assert _maquetar(("UNO DOS TRES", Estilo.LISTA), ("CUATRO", Estilo.LISTA)) == [
        ["- UNO DOS", "  TRES", "- CUATRO"]
    ]


def test_saltos_de_linea_y_bloque_vacio() -> None:
    assert _maquetar(("A\nB", Estilo.PARRAFO), ("", Estilo.PARRAFO), ("C", Estilo.PARRAFO)) == [
        ["  A", "B", "", "  C"]
    ]


def test_paginas_de_alto_fijo() -> None:
    assert _maquetar(("A\nB\nC\nD\nE", Estilo.TITULO), alto=2) == [["A", "B"], ["C", "D"], ["E"]]


def test_pagina_demasiado_estrecha() -> None:
    with pytest.raises(ValueError, match="caracteres"):
        maquetar([], 4, 10)
