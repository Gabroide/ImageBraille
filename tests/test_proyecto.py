"""Proyectos y configuración: ida y vuelta, archivos dañados, versiones y valores no válidos."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.nucleo import serializacion
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesImpresion,
    TipoCanal,
    cargar_configuracion,
    guardar_configuracion,
    ruta_configuracion,
)
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.linea import Color, Orientacion
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral
from imabraille.nucleo.proyecto import (
    EstadoProyecto,
    Proyecto,
    ProyectoNoValido,
    abrir_proyecto,
    guardar_proyecto,
)
from imabraille.nucleo.trazado import ModoDeteccion


def _proyecto() -> Proyecto:
    imagen = np.full((200, 300, 3), 255, np.uint8)
    cv2.line(imagen, (30, 50), (270, 50), (0, 0, 0), 5)
    cv2.line(imagen, (30, 150), (270, 150), (0, 0, 0), 5)
    estado = EstadoProyecto(
        nombre_imagen="árbol ñ.png",
        pagina=Pagina.desde_formato("A4", horizontal=True, distancia_mm=2.5, margen_mm=15),
        preproceso=OpcionesPreproceso(5, False, Umbral.MANUAL, 100),
        filtro=OpcionesFiltro(
            modo=ModoDeteccion.BORDES, grosor_max_px=20, tolerancia_mm=0.5,
            orientaciones=frozenset({Orientacion.HORIZONTAL, Orientacion.CURVA}),
            colores=frozenset({Color.NEGRO_GRIS}),
        ),
        manuales={"abc": True, "def-2": False},
        borrados=frozenset({(3, 4), (0, 0)}),
        anadidos=frozenset({(10, 11)}),
    )
    return Proyecto(cv2.imencode(".png", imagen)[1].tobytes(), estado)


def _reescribir(ruta: Path, contenido: object, imagen: bytes = b"x") -> None:
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("proyecto.json", json.dumps(contenido))
        archivo.writestr("imagen", imagen)


def _leer_json(ruta: Path) -> dict:
    with zipfile.ZipFile(ruta) as archivo:
        return json.loads(archivo.read("proyecto.json"))


def test_ida_y_vuelta(tmp_path: Path) -> None:
    ruta = tmp_path / "niño 1.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    vuelta = abrir_proyecto(ruta)
    assert vuelta == _proyecto()
    assert [p.name for p in tmp_path.iterdir()] == [ruta.name]  # sin temporales


def test_el_proyecto_abierto_da_la_misma_malla(tmp_path: Path) -> None:
    original = _proyecto()
    proceso = original.crear_proceso()
    primero = proceso.ejecutar(original.estado.preproceso, original.estado.filtro)
    quitada = primero.detectadas[0].identificador
    estado = replace(original.estado, manuales={quitada: False})
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(Proyecto(original.datos_imagen, estado), ruta)
    esperado = proceso.ejecutar(estado.preproceso, estado.filtro, estado.manuales)
    abierto = abrir_proyecto(ruta)
    obtenido = abierto.crear_proceso().ejecutar(
        abierto.estado.preproceso, abierto.estado.filtro, abierto.estado.manuales)
    assert np.array_equal(obtenido.malla.matriz, esperado.malla.matriz)
    assert obtenido.malla.tiene(10, 11)
    assert obtenido.malla.contar() < primero.malla.contar()


def test_si_falla_al_guardar_queda_el_anterior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    antes = ruta.read_bytes()

    def fallar(*_argumentos: object) -> None:
        raise OSError("disco lleno")

    monkeypatch.setattr(serializacion.os, "replace", fallar)
    with pytest.raises(OSError):
        guardar_proyecto(_proyecto(), ruta)
    assert ruta.read_bytes() == antes
    assert list(tmp_path.iterdir()) == [ruta]


def test_archivo_danado_o_ausente(tmp_path: Path) -> None:
    ruta = tmp_path / "p.imabraille"
    with pytest.raises(ProyectoNoValido, match="No se puede leer"):
        abrir_proyecto(ruta)
    guardar_proyecto(_proyecto(), ruta)
    datos = ruta.read_bytes()
    alterado = bytearray(datos)
    alterado[60] ^= 0xFF  # dentro del JSON comprimido
    sin_imagen = tmp_path / "sin_imagen.zip"
    with zipfile.ZipFile(sin_imagen, "w") as archivo:
        archivo.writestr("proyecto.json", "{}")
    for malo in (b"", b"hola", datos[: len(datos) // 2], bytes(alterado), sin_imagen.read_bytes()):
        ruta.write_bytes(malo)
        with pytest.raises(ProyectoNoValido, match="dañado"):
            abrir_proyecto(ruta)


def test_imagen_danada(tmp_path: Path) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(Proyecto(b"no es una imagen", _proyecto().estado), ruta)
    with pytest.raises(ValueError, match="árbol ñ.png"):
        abrir_proyecto(ruta).crear_proceso()


def test_version_futura_y_sin_version(tmp_path: Path) -> None:
    ruta = tmp_path / "p.imabraille"
    _reescribir(ruta, {"version": 14, "cosas": "nuevas"})
    with pytest.raises(ProyectoNoValido, match="más nueva"):
        abrir_proyecto(ruta)
    for contenido in ({}, [], {"version": "1"}, {"version": True}, {"version": 0}):
        _reescribir(ruta, contenido)
        with pytest.raises(ProyectoNoValido, match="versión"):
            abrir_proyecto(ruta)


@pytest.mark.parametrize(
    ("campos", "valor"),
    [
        (("pagina", "distancia_mm"), 3.0),
        (("pagina", "ancho_mm"), float("nan")),
        (("pagina", "margen_superior_mm"), 1e308),
        (("preproceso", "umbral"), "otro"),
        (("preproceso", "suavizado_px"), 4),
        (("preproceso", "invertir"), 1),
        (("filtro", "modo"), ["trazos"]),
        (("filtro", "colores"), "rojo"),
        (("filtro", "contraste_min"), 101),
        (("manuales",), {"a": "sí"}),
        (("borrados",), [[1, 2, 3]]),
        (("anadidos",), [[-1, 0]]),
        (("anadidos",), [[100000, 0]]),
        (("sobra",), 1),
    ],
)
def test_datos_no_validos(tmp_path: Path, campos: tuple[str, ...], valor: object) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    contenido = _leer_json(ruta)
    destino = contenido["estado"]
    for campo in campos[:-1]:
        destino = destino[campo]
    destino[campos[-1]] = valor
    _reescribir(ruta, contenido)
    with pytest.raises(ProyectoNoValido, match="datos no válidos"):
        abrir_proyecto(ruta)


def test_configuracion_ida_y_vuelta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    ruta = ruta_configuracion()
    assert ruta.parent == tmp_path / "ImaBraille"
    mapa = PREAJUSTES["Mapa"]
    configuracion = Configuracion(
        Pagina.desde_formato("A3"), mapa.preproceso, mapa.filtro,
        OpcionesImpresion(TipoCanal.RED, "Index", "10.0.0.5", 9101, 2, True, True),
    )
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion


def test_configuracion_ausente_o_corrupta(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    assert cargar_configuracion(ruta) == Configuracion()
    guardar_configuracion(Configuracion(), ruta)
    valido = json.loads(ruta.read_text(encoding="utf-8"))
    valido["configuracion"]["impresion"]["puerto"] = 0
    for malo in (b"", b"{", b"\xff\xfe", b"[]", b'{"version": 99}', json.dumps(valido).encode()):
        ruta.write_bytes(malo)
        assert cargar_configuracion(ruta) == Configuracion()


def test_los_proyectos_de_imagen_siguen_siendo_version_1(tmp_path: Path) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    assert _leer_json(ruta)["version"] == 1
    with zipfile.ZipFile(ruta) as archivo:
        assert sorted(archivo.namelist()) == ["imagen", "proyecto.json"]
