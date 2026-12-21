"""Generador y decodificador de trabajos Index."""

import numpy as np
import pytest

from imabraille.impresion.calibracion import pagina_calibracion
from imabraille.impresion.decodificador import TrabajoNoValido, decodificar
from imabraille.impresion.index_v5 import cabecera, codificar_matriz, generar_trabajo
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina


def _matriz(*filas: str) -> np.ndarray:
    return np.array([[c == "X" for c in fila] for fila in filas])


@pytest.mark.parametrize(
    ("filas", "esperado"),
    [
        (("X.", "..", "..", ".."), "41 0D 0A"),
        ((".X", ".X", ".X", ".X"), "40 4F 0D 0A"),
        (("XXXX", "X..X", "X..X", "XXXX"), "4F 49 49 4F 0D 0A"),
        (("....",) * 4 + ("X...",) + ("....",) * 3, "0D 0A 41 0D 0A"),
    ],
)
def test_vectores_del_documento(filas: tuple[str, ...], esperado: str) -> None:
    datos = codificar_matriz(_matriz(*filas))
    assert datos == bytes.fromhex(esperado)
    puntos = decodificar(
        b"\x1bDTM0,BI0,FO0,MI1,DP1,TD0,GD0,PN0,CH1,LP1,LS50,BT0;\x1b\x07"
        + datos + b"\x1b\x06\x1a"
    ).puntos
    relleno = len(filas[0]) - puntos.shape[1]
    assert np.array_equal(np.pad(puntos, ((0, 0), (0, relleno))), _matriz(*filas))


def test_cabecera_exacta_a4() -> None:
    pagina = Pagina.desde_formato("A4")
    assert cabecera(pagina, 1, 1) == (
        b"\x1bDTM0,BI0,FO0,MI1,DP1,TD0,GD0,PN0,CH32,LP28,LS50,BT0;"
    )
    assert cabecera(pagina, 3, 2) == (
        b"\x1bDTM0,BI0,FO0,MC3,MI2,DP1,TD0,GD0,PN0,CH32,LP28,LS50,BT0;"
    )


@pytest.mark.parametrize(("distancia", "gd"), [(2.0, b"GD0"), (2.5, b"GD1"), (1.6, b"GD2")])
def test_gd_por_distancia(distancia: float, gd: bytes) -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
    assert b"," + gd + b"," in cabecera(pagina, 1, 1)
    assert decodificar(generar_trabajo(MallaPuntos(pagina), pagina)).distancia_mm == distancia


def test_estructura_del_trabajo() -> None:
    pagina = Pagina.desde_formato("A4")
    datos = generar_trabajo(MallaPuntos(pagina), pagina)
    assert datos.startswith(cabecera(pagina, 1, 1) + b"\x1b\x07")
    assert datos.endswith(b"\r\n\x1b\x06\x1a")
    assert datos.count(b"\r\n") == pagina.filas // 4


@pytest.mark.parametrize("semilla", range(6))
def test_ida_y_vuelta_aleatoria(semilla: int) -> None:
    azar = np.random.default_rng(semilla)
    pagina = Pagina.desde_formato(
        "A4", horizontal=bool(semilla % 2), distancia_mm=(2.0, 2.5, 1.6)[semilla % 3]
    )
    malla = MallaPuntos(pagina)
    for fila, columna in np.argwhere(azar.random((pagina.filas, pagina.columnas)) < 0.1):
        malla.poner(int(fila), int(columna))
    copias, impactos = int(azar.integers(1, 5)), int(azar.integers(1, 4))
    trabajo = decodificar(generar_trabajo(malla, pagina, copias, impactos))
    assert (trabajo.copias, trabajo.impactos) == (copias, impactos)
    assert np.array_equal(trabajo.a_malla(pagina).matriz, malla.matriz)


def test_calibracion_aceptada_por_el_decodificador() -> None:
    pagina = Pagina.desde_formato("A4")
    malla = pagina_calibracion(pagina)
    vuelta = decodificar(generar_trabajo(malla, pagina)).a_malla(pagina)
    assert np.array_equal(vuelta.matriz, malla.matriz)
    assert all(malla.matriz[0]) and all(malla.matriz[-1])
    assert all(malla.matriz[:, 0]) and all(malla.matriz[:, -1])
    assert malla.tiene(9, 10) and not malla.tiene(9, 11)


def test_parametros_no_validos_en_el_generador() -> None:
    pagina = Pagina.desde_formato("A4")
    malla = MallaPuntos(pagina)
    with pytest.raises(ValueError, match="copias"):
        generar_trabajo(malla, pagina, copias=0)
    with pytest.raises(ValueError, match="impactos"):
        generar_trabajo(malla, pagina, impactos=4)
    with pytest.raises(ValueError, match="página"):
        generar_trabajo(malla, Pagina.desde_formato("A3"))


_BUENO = b"\x1bDTM0,BI0,FO0,MI1,DP1,TD0,GD0,PN0,CH32,LP28,LS50,BT0;\x1b\x07A\r\n\x1b\x06\x1a"


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (b"hola", "ESC D"),
        (_BUENO.replace(b";", b""), "«;»"),
        (_BUENO.replace(b"TD0", b"TD1"), "TD0"),
        (_BUENO.replace(b"PN0,", b""), "orden"),
        (_BUENO.replace(b"BT0", b"XX0"), "desconocido"),
        (_BUENO.replace(b"MI1", b"MI4"), "MI4"),
        (_BUENO.replace(b"GD0", b"GD3"), "GD3"),
        (_BUENO.replace(b"\x1b\x07", b""), "1B 07"),
        (_BUENO[:-1], "1B 06 1A"),
        (_BUENO.replace(b"A\r\n", b"Z\r\n"), "5A"),
        (_BUENO.replace(b"A\r\n", b"A"), "0D 0A"),
    ],
)
def test_decodificador_rechaza(datos: bytes, mensaje: str) -> None:
    with pytest.raises(TrabajoNoValido, match=mensaje):
        decodificar(datos)


def test_a_malla_rechaza_otra_pagina() -> None:
    pagina = Pagina.desde_formato("A4")
    trabajo = decodificar(generar_trabajo(MallaPuntos(pagina), pagina))
    with pytest.raises(TrabajoNoValido, match="mm entre puntos"):
        trabajo.a_malla(Pagina.desde_formato("A4", distancia_mm=2.5))
    with pytest.raises(TrabajoNoValido, match="CH"):
        trabajo.a_malla(Pagina.desde_formato("A3"))
