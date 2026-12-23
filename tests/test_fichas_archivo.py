"""Archivos `.imaficha`: ida y vuelta con proyectos incrustados, archivos dañados y datos no válidos."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.formato import FichaNoValida, abrir_ficha, guardar_ficha
from imabraille.nucleo.fichas.modelo import (
    Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialArchivo, MaterialIncrustado,
)
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)


def _material(tmp_path: Path) -> MaterialArchivo:
    ruta = tmp_path / "parábola.imabraille"
    guardar_proyecto(EstadoGrafica(
        (DatosFuncion((DatosTramo("cuadratica"),)),), (), PAGINA,
        DatosVentana("-4", "4", "-2", "10", "1", "2"), OpcionesGrafica(), Tabla.ESPANOL), ruta)
    return MaterialArchivo(ruta)


def _ficha(*ejercicios: Ejercicio, tabla: Tabla = Tabla.ESPANOL) -> Ficha:
    return Ficha(Cabecera("Funciones", curso="3 B"), ejercicios, PAGINA, tabla)


def test_ida_y_vuelta_con_un_proyecto_incrustado(tmp_path: Path) -> None:
    material = _material(tmp_path)
    ficha = _ficha(
        Ejercicio("Suma.", lineas_respuesta=3, solucion="Cinco."),
        Ejercicio("Halla el vértice.", material), tabla=Tabla.GALLEGO)
    paginas, ruta = componer(ficha), tmp_path / "ficha.imaficha"
    contenido = material.leer()
    guardar_ficha(ficha, ruta)
    material.ruta.unlink()  # la ficha es autónoma
    abierta = abrir_ficha(ruta)
    incrustado = MaterialIncrustado("parábola.imabraille", contenido)
    assert abierta == replace(ficha, ejercicios=(
        ficha.ejercicios[0], replace(ficha.ejercicios[1], material=incrustado)))
    vuelta = componer(abierta)
    assert vuelta[0] == paginas[0]
    assert np.array_equal(vuelta[1].malla.matriz, paginas[1].malla.matriz)
    otra = tmp_path / "otra.imaficha"
    guardar_ficha(abierta, otra)
    assert abrir_ficha(otra) == abierta


@pytest.mark.parametrize(("cambio", "quitar", "error"), [
    ({"version": 99}, False, "más nueva"), ({"version": "1"}, False, "no es una ficha"),
    ({"ficha": {}}, False, "datos no válidos"), ({}, True, "le falta"),
])
def test_archivo_danado(tmp_path: Path, cambio: dict, quitar: bool, error: str) -> None:
    ruta = tmp_path / "ficha.imaficha"
    guardar_ficha(_ficha(Ejercicio("Mira.", _material(tmp_path))), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        contenido = json.loads(archivo.read("ficha.json")) | cambio
        proyecto = archivo.read("materiales/1.imabraille")
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("ficha.json", json.dumps(contenido))
        if not quitar:
            archivo.writestr("materiales/1.imabraille", proyecto)
    with pytest.raises(FichaNoValida, match=error):
        abrir_ficha(ruta)


def test_archivo_que_no_es_una_ficha(tmp_path: Path) -> None:
    ruta = tmp_path / "x.imaficha"
    with pytest.raises(FichaNoValida, match="No se puede leer"):
        abrir_ficha(ruta)
    ruta.write_bytes(b"nada")
    with pytest.raises(FichaNoValida, match="no es una ficha"):
        abrir_ficha(ruta)


@pytest.mark.parametrize("crear", [
    lambda: Cabecera(" "), lambda: Ejercicio(" "), lambda: Ejercicio("a", lineas_respuesta=-1),
    lambda: Ejercicio("a", lineas_respuesta=51)])
def test_datos_no_validos(crear) -> None:
    with pytest.raises(ErrorFicha):
        crear()
