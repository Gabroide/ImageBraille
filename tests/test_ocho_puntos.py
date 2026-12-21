"""Malla en bloques de 8 puntos: texto, posiciones y desplazamiento."""

import json
from pathlib import Path

import pytest

from imabraille.nucleo.braille.ocho_puntos import (
    CELDAS_MAX, CELDAS_MIN, Bloques, bloques_de, texto_de_bloque,
)
from imabraille.nucleo.configuracion import (
    Configuracion, cargar_configuracion, guardar_configuracion,
)
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

BITS = {(0, 0): 1, (1, 0): 2, (2, 0): 4, (0, 1): 8, (1, 1): 16, (2, 1): 32, (3, 0): 64, (3, 1): 128}


def _malla(*puntos: tuple[int, int]) -> MallaPuntos:
    """A4 a 2,0 mm: 136 filas por 94 columnas, es decir, 34 líneas de 47 celdas."""
    return MallaPuntos(Pagina.desde_formato("A4", distancia_mm=2.0)).con_puntos(puntos)


@pytest.mark.parametrize(("punto", "bit"), BITS.items())
def test_bit_de_cada_punto(punto: tuple[int, int], bit: int) -> None:
    assert texto_de_bloque(_malla(punto), 40, 0)[0] == chr(0x2800 + bit)


def test_ejemplo_del_documento() -> None:
    texto = texto_de_bloque(_malla((0, 0), (1, 0), (1, 1), (3, 1)), 40, 0)
    assert texto[0] == chr(0x2800 + 147) == "⢓"


def test_texto_de_cada_bloque() -> None:
    malla = _malla((4, 80), (135, 93))
    primero, segundo = (texto_de_bloque(malla, 40, h).split("\n") for h in (0, 1))
    assert [len(linea) for linea in primero] == [40] * 34
    assert [len(linea) for linea in segundo] == [7] * 34
    assert set("".join(primero)) == {"⠀"}
    assert (segundo[1][0], segundo[33][6]) == ("⠁", "⢀")


@pytest.mark.parametrize(
    ("columnas", "ancho", "bloques"),
    [(94, 40, 2), (188, 40, 3), (80, 40, 1), (81, 40, 2), (94, 20, 3), (1, 8, 1)])
def test_bloques_horizontales(columnas: int, ancho: int, bloques: int) -> None:
    assert Bloques(136, columnas, ancho).horizontales == bloques


def test_posicion_ida_y_vuelta() -> None:
    bloques = bloques_de(_malla(), 40)
    for fila in range(136):
        for columna in range(94):
            _, horizontal = bloques.bloque((fila, columna))
            linea, caracter = bloques.posicion((fila, columna))
            # Vuelve al primer punto de su celda, y de ahí a la misma posición.
            punto = bloques.punto(horizontal, linea, caracter)
            assert punto == (fila - fila % 4, columna - columna % 2)
            assert bloques.posicion(punto) == (linea, caracter)
            assert bloques.bloque(punto) == bloques.bloque((fila, columna))


def test_cursor_al_final_de_la_linea() -> None:
    bloques = bloques_de(_malla(), 40)
    assert bloques.punto(0, 2, 40) == (8, 78)
    assert bloques.punto(1, 2, 7) == (8, 92)


def test_filas_y_columnas_impares() -> None:
    bloques = Bloques(5, 3, 8)
    assert (bloques.lineas, bloques.celdas) == (2, 2)
    assert bloques.punto(0, *bloques.posicion((4, 2))) == (4, 2)


def test_desplazar() -> None:
    bloques = bloques_de(_malla(), 40)
    assert bloques.desplazar((9, 31), 0, 1) == (8, 80)
    assert bloques.desplazar((9, 85), 0, -1) == (8, 0)
    assert bloques.desplazar((9, 85), 1, 0) == (48, 84)
    assert bloques.desplazar((116, 0), 1, 0) == (132, 0)  # el último bloque es más corto
    for punto, vertical, horizontal in (((0, 0), -1, 0), ((0, 0), 0, -1), ((135, 0), 1, 0), ((0, 93), 0, 1)):
        assert bloques.desplazar(punto, vertical, horizontal) is None


def test_descripcion() -> None:
    bloques = bloques_de(_malla(), 40)
    assert bloques.descripcion((0, 0)) == "Filas 1 a 40 de 136, columnas 1 a 80 de 94"
    assert bloques.descripcion((135, 93)) == "Filas 121 a 136 de 136, columnas 81 a 94 de 94"


def test_configuracion_con_celdas_y_antigua(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(celdas_linea=32)
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["celdas_linea"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()


@pytest.mark.parametrize("celdas", [CELDAS_MIN - 1, CELDAS_MAX + 1])
def test_celdas_no_validas(celdas: int) -> None:
    with pytest.raises(ValueError, match="entre"):
        Configuracion(celdas_linea=celdas)
