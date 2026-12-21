"""Modo transparente, trabajo mixto, imagen a texto y formatos de archivo."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.__main__ import main
from imabraille.impresion.decodificador import TrabajoNoValido, decodificar
from imabraille.impresion.exportadores import (
    FORMATOS_IMAGEN,
    Formato,
    completar_ruta,
    exportar,
    leer_bra,
    leer_brf,
)
from imabraille.impresion.index_v5 import cabecera, codificar_linea_texto, generar_documento
from imabraille.nucleo.braille.celdas import CeldaNoValida
from imabraille.nucleo.braille.imagen_texto import malla_a_texto
from imabraille.nucleo.braille.traductor import CARPETA
from imabraille.nucleo.documento_braille import DocumentoNoValido, PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import DISTANCIAS_MM, Pagina

PAGINA = Pagina.desde_formato("A4")


def _aleatorias(semilla: int) -> list[PaginaTexto]:
    """Páginas con líneas de todas las longitudes y máscaras, y alguna vacía."""
    azar = np.random.default_rng(semilla)
    return [
        PaginaTexto.desde_lineas(
            azar.integers(0, 64, azar.integers(0, PAGINA.caracteres_por_linea + 1)).tolist()
            for _ in range(lineas)
        )
        for lineas in (PAGINA.lineas_por_pagina, 0, 5)
    ]


def _malla(*puntos: tuple[int, int], pagina: Pagina = PAGINA) -> MallaPuntos:
    malla = MallaPuntos(pagina)
    for fila, columna in puntos:
        malla.poner(fila, columna)
    return malla


def _puntos_texto(hoja: PaginaTexto) -> np.ndarray:
    """Array de puntos (3 filas y 2 columnas por celda) de una página de texto."""
    puntos = np.zeros((3 * PAGINA.lineas_por_pagina, 2 * 50), np.uint8)
    for fila, linea in enumerate(hoja.lineas):
        for columna, mascara in enumerate(linea):
            for punto in range(6):
                if mascara >> punto & 1:
                    puntos[3 * fila + punto % 3, 2 * columna + punto // 3] = 1
    return puntos


# Modo transparente.
def test_vectores_transparentes() -> None:
    assert codificar_linea_texto((1, 7)) == bytes.fromhex("1B5C020001070D0A")
    assert codificar_linea_texto((63, 0, 1)) == bytes.fromhex("1B5C03007700010D0A")
    assert codificar_linea_texto(()) == codificar_linea_texto((0, 0)) == b"\r\n"


def test_linea_de_mas_de_127_celdas_rechazada() -> None:
    assert codificar_linea_texto((1,) * 127)[2] == 127
    with pytest.raises(ValueError, match="127"):
        codificar_linea_texto((1,) * 128)


def test_bytes_del_trabajo_de_texto() -> None:
    paginas = [PaginaTexto(((1, 7), (), (1,))), PaginaTexto(((7,),))]
    assert generar_documento(paginas, PAGINA) == cabecera(PAGINA, 1, 1) + bytes.fromhex(
        "1B5C020001070D0A 0D0A 1B5C0100010D0A 0C 1B5C0100070D0A 1A"
    )


@pytest.mark.parametrize("semilla", range(5))
def test_decodificador_del_trabajo_mixto(semilla: int) -> None:
    textos = _aleatorias(semilla)
    malla = _malla((0, 0), (50, 31), (PAGINA.filas - 1, PAGINA.columnas - 1))
    trabajo = decodificar(generar_documento([textos[0], PaginaGrafica(malla), *textos[1:]], PAGINA))
    primera, grafica, *resto = trabajo.a_paginas(PAGINA)
    assert [primera, *resto] == textos
    assert np.array_equal(grafica.malla.matriz, malla.matriz)
    with pytest.raises(TrabajoNoValido, match="única página"):
        trabajo.a_malla(PAGINA)


@pytest.mark.parametrize(("cuerpo", "mensaje"), [
    ("1B5C2100010D0A1A", "Longitud"),
    ("1B5C0101010D0A1A", "Longitud"),
    ("1B5C1A", "Longitud"),
    ("1B5C0100080D0A1A", "08"),
    ("1B5C0100011A", "0D 0A"),
    ("1B07410D0A1A", "1B 06"),
    ("1B5C0100010D0A411A", "41"),
    ("1B5C0100010D0A" * 29 + "1A", "LP"),
])
def test_decodificador_rechaza_texto(cuerpo: str, mensaje: str) -> None:
    with pytest.raises(TrabajoNoValido, match=mensaje):
        decodificar(cabecera(PAGINA, 1, 1) + bytes.fromhex(cuerpo))


@pytest.mark.parametrize("formato", Formato)
def test_documento_que_no_cabe(formato: Formato) -> None:
    for paginas in (
        [],
        [PaginaTexto(((1,) * 33,))],
        [PaginaTexto(((1,),) * 29)],
        [PaginaGrafica(MallaPuntos(Pagina.desde_formato("A3")))],
    ):
        with pytest.raises(DocumentoNoValido):
            exportar(paginas, PAGINA, formato)


# BRF, BRA y Unicode.
@pytest.mark.parametrize("semilla", range(3))
@pytest.mark.parametrize(("formato", "leer"), [(Formato.BRF, leer_brf), (Formato.BRA, leer_bra)])
def test_ida_y_vuelta(formato: Formato, leer, semilla: int) -> None:
    paginas = _aleatorias(semilla)
    assert leer(exportar(paginas, PAGINA, formato)) == paginas


def test_contenido_de_cada_formato() -> None:
    paginas = [PaginaTexto(((1, 7), (), (3,))), PaginaTexto(((63,),))]
    assert exportar(paginas, PAGINA, Formato.BRF) == b"AL\r\n\r\nB\r\n\f=\r\n"
    assert exportar(paginas, PAGINA, Formato.BRA) == b"al\r\n\r\nb\r\n\f\\\r\n"
    assert exportar(paginas, PAGINA, Formato.TXT).decode("utf-8") == "⠁⠇\r\n\r\n⠃\r\n\f⠿\r\n"


def test_lectura_tolerante() -> None:
    assert leer_brf(b"al\n\nb\n\f\x1a") == [PaginaTexto(((1, 7), (), (3,)))]
    with pytest.raises(CeldaNoValida, match="F1"):
        leer_brf(b"a\xf1")


def test_completar_ruta() -> None:
    def completar(nombre: str) -> tuple[str, Formato]:
        ruta, formato = completar_ruta(Path(nombre), FORMATOS_IMAGEN, Formato.BRF)
        return ruta.name, formato

    assert completar("mapa") == ("mapa.brf", Formato.BRF)
    assert completar("mapa.v2") == ("mapa.v2.brf", Formato.BRF)
    assert completar("mapa.BRA") == ("mapa.BRA", Formato.BRA)


# Imagen a texto.
def test_puntos_de_la_imagen_en_su_sitio() -> None:
    # 2 mm: la fila 5 está a 10 mm (línea 2) y la columna 3, a 6 mm (celda 2).
    assert malla_a_texto(_malla((0, 0), (5, 3))).lineas == ((1,), (0, 1))


@pytest.mark.parametrize("distancia", DISTANCIAS_MM)
def test_linea_horizontal_y_vertical_continuas(distancia: float) -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
    for numero in range(0, pagina.columnas, 1):
        horizontal = _malla(*((numero, c) for c in range(pagina.columnas)), pagina=pagina)
        filas, columnas = np.nonzero(_puntos_texto(malla_a_texto(horizontal)))
        assert len(set(filas)) == 1
        assert list(columnas) == list(range(columnas.size)) and columnas.size >= 60
        vertical = _malla(*((f, numero) for f in range(pagina.filas)), pagina=pagina)
        filas, columnas = np.nonzero(_puntos_texto(malla_a_texto(vertical)))
        assert len(set(columnas)) == 1
        assert list(filas) == list(range(filas.size)) and filas.size >= 80


@pytest.mark.parametrize("distancia", DISTANCIAS_MM)
def test_curva_sigue_siendo_una_sola_linea(distancia: float) -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
    lienzo = np.zeros((pagina.filas, pagina.columnas), np.uint8)
    cv2.circle(lienzo, (35, 45), 30, 1)
    malla = _malla(*((int(f), int(c)) for f, c in np.argwhere(lienzo)), pagina=pagina)
    piezas, _ = cv2.connectedComponents(_puntos_texto(malla_a_texto(malla)), connectivity=8)
    assert piezas == 2  # fondo y círculo


def test_exportar_imagen_en_los_tres_formatos() -> None:
    malla = _malla(*((10, c) for c in range(PAGINA.columnas)))
    hojas = [PaginaGrafica(malla)]
    assert decodificar(exportar(hojas, PAGINA, Formato.IBE, 2)).impactos == 2
    texto = [malla_a_texto(malla)]
    assert leer_brf(exportar(hojas, PAGINA, Formato.BRF)) == texto
    assert leer_bra(exportar(hojas, PAGINA, Formato.BRA)) == texto


@pytest.mark.skipif(not (CARPETA / "liblouis.dll").is_file(), reason="falta la DLL de liblouis")
def test_cli_prueba_mixta(tmp_path: Path) -> None:
    salida = tmp_path / "salida" / "mixta.ibe"
    assert main(["prueba-mixta", "--salida", str(salida)]) == 0
    paginas = decodificar(salida.read_bytes()).a_paginas(PAGINA)
    assert [type(hoja) for hoja in paginas] == [PaginaTexto, PaginaGrafica, PaginaTexto]
    assert all(paginas[1].malla.matriz[0]) and not paginas[1].malla.tiene(8, 1)
    preguntas: list[str] = []
    assert main(
        ["imprimir", str(salida), "--cola", "Index"], lambda t: preguntas.append(t) or "n"
    ) == 1
    assert "3 página(s), 2 de texto" in preguntas[0]
