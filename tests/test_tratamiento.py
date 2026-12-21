"""Lógica de la ventana de textos: representaciones, páginas, avisos y recuentos."""

import pytest

from imabraille.nucleo.braille.celdas import CeldaNoValida
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import CARPETA
from imabraille.nucleo.braille.tratamiento import (
    MAX_AVISOS,
    Representacion,
    contar,
    decodificar_texto,
    lineas_a_paginas,
    lineas_a_texto,
    mensaje_avisos,
    paginas_a_lineas,
    signos_sin_traducir,
    texto_a_paginas,
)
from imabraille.nucleo.documento_braille import PaginaTexto

con_dll = pytest.mark.skipif(
    not (CARPETA / "liblouis.dll").is_file(), reason="falta vendor/liblouis/liblouis.dll"
)


@pytest.mark.parametrize("representacion", list(Representacion))
def test_ida_y_vuelta_de_cada_representacion(representacion: Representacion) -> None:
    lineas = [tuple(range(64)), (), (1, 0, 3)]
    assert representacion.leer(representacion.mostrar(lineas)) == lineas


def test_misma_celda_en_cada_representacion() -> None:
    assert [r.mostrar([(1, 3, 47)]) for r in Representacion] == ["⠁⠃⠯", "AB&", "ab&"]


def test_espacio_corriente_en_unicode() -> None:
    assert Representacion.UNICODE.leer("⠁ ⠃") == [(1, 0, 3)]


def test_caracter_no_valido_indica_la_linea() -> None:
    with pytest.raises(CeldaNoValida, match="Línea 2: .*'b'"):
        Representacion.UNICODE.leer("⠁\nb")


def test_paginas_a_lineas_y_vuelta() -> None:
    paginas = [PaginaTexto(((1,),)), PaginaTexto(()), PaginaTexto(((2,), (3,)))]
    lineas = paginas_a_lineas(paginas, 3)
    assert lineas == [(1,), (), (), (), (), (), (2,), (3,)]
    assert lineas_a_paginas(lineas, 3) == paginas


def test_pagina_mas_larga_que_el_papel_sigue_en_la_siguiente() -> None:
    paginas = [PaginaTexto(((1,),) * 4), PaginaTexto(((2,),))]
    assert lineas_a_paginas(paginas_a_lineas(paginas, 3), 3) == [
        PaginaTexto(((1,),) * 3), PaginaTexto(((1,),)), PaginaTexto(((2,),))]


def test_lineas_vacias_no_dan_paginas() -> None:
    assert lineas_a_paginas([(), (0, 0)], 1) == []


def test_mensaje_de_avisos() -> None:
    assert mensaje_avisos(signos_sin_traducir("hola\\1/x\\\n\\456/ a \\45/\nb\\6/")) == (
        "Signos sin traducir: 4.\nLínea 1: puntos 1.\n"
        "Línea 2: puntos 4-5-6, 4-5.\nLínea 3: puntos 6.")
    assert mensaje_avisos(signos_sin_traducir("a\\b/")) == ""


def test_mensaje_de_avisos_se_acorta() -> None:
    renglones = mensaje_avisos([(n, "6") for n in range(1, MAX_AVISOS + 4)]).split("\n")
    assert len(renglones) == MAX_AVISOS + 2 and renglones[-1] == "Y en 3 líneas más."


def test_contar() -> None:
    assert contar("") == (0, 0)
    assert contar("ab\n\nc") == (3, 3)


@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_decodificar_texto(codificacion: str) -> None:
    assert decodificar_texto("año\r\nñu".encode(codificacion)) == "año\nñu"


@con_dll
def test_texto_a_braille_y_vuelta() -> None:
    paginas = texto_a_paginas("hola\n\nadiós", Tabla.ESPANOL, 20, 2)
    assert [len(p.lineas) for p in paginas] == [1, 1]
    lineas = paginas_a_lineas(paginas, 2)
    assert lineas_a_texto(lineas, Tabla.ESPANOL) == "  hola\n\n  adiós"


@con_dll
def test_retrotraduccion_indica_la_linea_del_signo() -> None:
    texto = lineas_a_texto([(1,), (1, 63)], Tabla.ESPANOL)
    assert signos_sin_traducir(texto) == [(2, "123456")]
