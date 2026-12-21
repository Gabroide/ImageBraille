"""Gráficas en proyectos versiones 3 y 4: ida y vuelta, misma malla y datos no válidos."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.definicion import DatosLimite, DatosTramo, DatosVentana, ErrorDatos
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion, DatosRegion
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.regiones import TipoRegion
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import ProyectoNoValido, abrir_proyecto, guardar_proyecto
from imabraille.nucleo.regiones.modelo import Trama

ESTADO = EstadoGrafica(
    funciones=(DatosFuncion((
        DatosTramo("cuadratica", superior=DatosLimite(False, "0")),
        DatosTramo("libre", {"expresion": "x + 1"}, DatosLimite(False, "0", True)),
    )),),
    regiones=(),
    pagina=Pagina.desde_formato("A4", horizontal=True, distancia_mm=2.5),
    ventana=DatosVentana("-pi", "5", "-2", "10", "1", ""),
    opciones=OpcionesGrafica(cuadricula=True, misma_escala=True),
    tabla=Tabla.CATALAN,
    borrados=frozenset({(3, 4)}),
    anadidos=frozenset({(10, 11), (0, 0)}),
)


VARIAS = replace(
    ESTADO,
    funciones=(
        DatosFuncion((DatosTramo("cuadratica"),), Estilo.PUNTEADA),
        DatosFuncion((DatosTramo("lineal", {"n": "2"}),), Estilo.CONTINUA),
    ),
    regiones=(
        DatosRegion(TipoRegion.ENTRE, 0, Trama.VERTICAL, 1, "-1", "2"),
        DatosRegion(TipoRegion.ENCIMA, 1, Trama.DISPERSO),
    ),
    borrados=frozenset(), anadidos=frozenset(),
)


def _contenido(ruta: Path) -> dict:
    with zipfile.ZipFile(ruta) as archivo:
        assert archivo.namelist() == ["proyecto.json"]
        return json.loads(archivo.read("proyecto.json"))


def test_ida_y_vuelta(tmp_path: Path) -> None:
    ruta = tmp_path / "función.imabraille"
    guardar_proyecto(ESTADO, ruta)
    contenido = _contenido(ruta)
    assert contenido["version"] == 3
    # Los campos de siempre: también la abre una versión anterior del programa.
    assert set(contenido["estado"]) == {
        "tramos", "pagina", "ventana", "opciones", "tabla", "borrados", "anadidos"}
    abierto = abrir_proyecto(ruta)
    assert abierto == ESTADO
    original, repetida = terminar(ESTADO), terminar(abierto)
    assert repetida.grafica.modelo == original.grafica.modelo
    assert repetida.grafica.escala == original.grafica.escala
    assert np.array_equal(repetida.grafica.malla.matriz, original.grafica.malla.matriz)
    assert original.grafica.malla.contar() > 0


def test_ida_y_vuelta_con_varias_funciones(tmp_path: Path) -> None:
    ruta = tmp_path / "varias.imabraille"
    guardar_proyecto(VARIAS, ruta)
    assert _contenido(ruta)["version"] == 4
    abierto = abrir_proyecto(ruta)
    assert abierto == VARIAS
    grafica = terminar(abierto).grafica
    assert [(c.clave, c.estilo) for c in grafica.modelo.curvas] == [
        ("a", Estilo.PUNTEADA), ("b", Estilo.CONTINUA)]
    assert [r.tipo for r in grafica.regiones] == [TipoRegion.ENTRE, TipoRegion.ENCIMA]
    sin_regiones = terminar(replace(abierto, regiones=())).grafica
    assert grafica.malla.contar() > sin_regiones.malla.contar()


@pytest.mark.parametrize("cambio", [
    {"funciones": (replace(ESTADO.funciones[0], estilo=Estilo.DISCONTINUA),)},
    {"regiones": (DatosRegion(TipoRegion.BAJO, 0, Trama.DENSO, None, "0", "1"),)},
])
def test_una_funcion_con_estilo_o_region_usa_la_version_4(tmp_path: Path, cambio: dict) -> None:
    ruta, estado = tmp_path / "p.imabraille", replace(ESTADO, **cambio)
    guardar_proyecto(estado, ruta)
    assert _contenido(ruta)["version"] == 4 and abrir_proyecto(ruta) == estado


@pytest.mark.parametrize(
    ("campos", "valor"),
    [
        (("funciones",), []),
        (("funciones", 1, "estilo"), "punteada"),  # el de la otra
        (("regiones", 0, "otra"), 2),
        (("regiones", 0, "funcion"), -1),
        (("regiones", 0, "otra"), 0),
        (("regiones", 0, "superior"), "-3"),
        (("regiones", 0, "trama"), "lunares"),
    ],
)
def test_datos_no_validos_con_varias(
    tmp_path: Path, campos: tuple[str | int, ...], valor: object
) -> None:
    _comprobar_no_valido(tmp_path, VARIAS, campos, valor)


def test_una_funcion_se_guarda_sin_los_limites_escritos() -> None:
    r = Recorrido()
    r.actual = DatosTramo("lineal", {"m": "3/4"}, superior=DatosLimite(False, "no vale"))
    assert r.definicion() == (DatosTramo("lineal", {"m": "3/4"}),)
    r.a_trozos = True
    assert r.definicion() == ()


@pytest.mark.parametrize(
    ("campos", "valor"),
    [
        (("tramos",), []),
        (("tramos", 0, "tipo"), "otro"),
        (("tramos", 0, "parametros"), {"a": "0"}),
        (("tramos", 0, "parametros"), {"z": "1"}),
        (("tramos", 1, "parametros"), {"expresion": "__import__('os')"}),
        (("tramos", 0, "superior", "texto"), "1"),  # se solapan
        (("ventana", "x_min"), "6"),
        (("ventana", "x_min"), -5),
        (("opciones", "cuadricula"), 1),
        (("opciones", "simbolos", "notable", "dibujo"), ["XX", "XX"]),
        (("tabla",), "FRANCES"),
        (("anadidos",), [[100000, 0]]),
        (("sobra",), 1),
    ],
)
def test_datos_no_validos(tmp_path: Path, campos: tuple[str | int, ...], valor: object) -> None:
    _comprobar_no_valido(tmp_path, ESTADO, campos, valor)


def _comprobar_no_valido(
    tmp_path: Path, estado: EstadoGrafica, campos: tuple[str | int, ...], valor: object
) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(estado, ruta)
    contenido = _contenido(ruta)
    destino = contenido["estado"]
    for campo in campos[:-1]:
        destino = destino[campo]
    destino[campos[-1]] = valor
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("proyecto.json", json.dumps(contenido))
    with pytest.raises(ProyectoNoValido, match="datos no válidos"):
        abrir_proyecto(ruta)


def test_estado_no_valido() -> None:
    with pytest.raises(ErrorDatos):
        replace(ESTADO, ventana=replace(ESTADO.ventana, x_min=""))
