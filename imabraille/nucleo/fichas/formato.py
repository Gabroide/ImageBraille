"""Archivos `.imaficha`: ZIP con un JSON y los proyectos de los ejercicios.

Los proyectos van dentro para que la ficha se pueda llevar a otro ordenador. Solo se guarda la
plantilla: las copias con el nombre de un alumno se componen cada vez.
"""

import io
import json
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import leer_proyecto
from imabraille.nucleo.serializacion import DatosNoValidos, a_json, desde_json, escribir_seguro

from .material import leer_material
from .modelo import Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialIncrustado
from .pautas import Pauta
from .variantes import Variantes

EXTENSION = ".imaficha"
VERSION = 1
_ENTRADA_JSON = "ficha.json"
_ENTRADA_MATERIAL = "materiales/{}.imabraille"


class FichaNoValida(ValueError):
    """El archivo no se puede abrir como ficha; el mensaje es para el usuario."""


@dataclass(frozen=True)
class _EjercicioGuardado:
    """`material` es el nombre de su proyecto; el contenido está en la entrada con su número."""

    enunciado: str
    material: str | None
    lineas_respuesta: int
    solucion: str
    pauta: Pauta | None
    variantes: Variantes | None


@dataclass(frozen=True)
class _FichaGuardada:
    cabecera: Cabecera
    ejercicios: tuple[_EjercicioGuardado, ...]
    pagina: Pagina
    tabla: Tabla
    semilla: int


def guardar_ficha(ficha: Ficha, ruta: Path) -> None:
    """Guarda la ficha con una copia de sus proyectos, sin dañar el archivo anterior si falla.

    Lanza `ErrorFicha` si un proyecto no se puede leer y `OSError` si no se puede escribir.
    """
    escribir_seguro(ruta, escribir_ficha(ficha))


def escribir_ficha(ficha: Ficha) -> bytes:
    """Contenido del archivo de la ficha. Lanza `ErrorFicha` si un proyecto no se puede leer."""
    entradas, ejercicios = {}, []
    for numero, ejercicio in enumerate(ficha.ejercicios, 1):
        material = ejercicio.material
        if material is not None:
            try:
                datos = leer_material(material)
                leer_proyecto(datos, material.nombre)  # no se guarda uno que no se podría abrir
            except ValueError as error:
                raise ErrorFicha(M_("Ejercicio {n}: {error}", n=numero, error=error)) from error
            entradas[_ENTRADA_MATERIAL.format(numero)] = datos
        ejercicios.append(_EjercicioGuardado(
            ejercicio.enunciado, None if material is None else material.nombre,
            ejercicio.lineas_respuesta, ejercicio.solucion, ejercicio.pauta, ejercicio.variantes))
    guardada = _FichaGuardada(
        ficha.cabecera, tuple(ejercicios), ficha.pagina, ficha.tabla, ficha.semilla)
    contenido = {"version": VERSION, "ficha": a_json(guardada)}
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr(_ENTRADA_JSON, json.dumps(contenido, ensure_ascii=False, indent=1))
        for nombre, datos in entradas.items():
            archivo.writestr(nombre, datos)
    return memoria.getvalue()


def abrir_ficha(ruta: Path) -> Ficha:
    """Lee y valida una ficha. Lanza `FichaNoValida`. Sus proyectos se comprueban al componerla."""
    try:
        datos = ruta.read_bytes()
    except OSError as error:
        raise FichaNoValida(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error
    return leer_ficha(datos, ruta.name)


def leer_ficha(datos: bytes, nombre: str) -> Ficha:
    """Como `abrir_ficha`, con el contenido del archivo; `nombre` es para los mensajes."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as archivo:
            contenido = json.loads(archivo.read(_ENTRADA_JSON).decode("utf-8"))
            entradas = {n: archivo.read(n) for n in archivo.namelist() if n != _ENTRADA_JSON}
    except (zipfile.BadZipFile, zlib.error, KeyError, EOFError, ValueError, RuntimeError) as error:
        raise FichaNoValida(M_(
            "«{nombre}» está dañado o no es una ficha de ImaBraille. Pruebe con una copia "
            "anterior.", nombre=nombre)) from error
    version = contenido.get("version") if isinstance(contenido, dict) else None
    if type(version) is not int or version < 1:
        raise FichaNoValida(M_(
            "«{nombre}» está dañado o no es una ficha de ImaBraille. Pruebe con una copia "
            "anterior.", nombre=nombre))
    if version > VERSION:
        raise FichaNoValida(M_(
            "«{nombre}» se guardó con una versión más nueva de ImaBraille. "
            "Actualice el programa para abrirlo.", nombre=nombre))
    try:
        guardada = desde_json(_FichaGuardada, contenido.get("ficha"))
        ejercicios = tuple(
            Ejercicio(
                e.enunciado,
                None if e.material is None else MaterialIncrustado(
                    e.material, entradas[_ENTRADA_MATERIAL.format(numero)]),
                e.lineas_respuesta, e.solucion, e.pauta, e.variantes)
            for numero, e in enumerate(guardada.ejercicios, 1))
    except KeyError as error:
        raise FichaNoValida(M_(
            "«{nombre}» está dañado: le falta «{falta}». Pruebe con una copia anterior.",
            nombre=nombre, falta=error.args[0])) from error
    except (DatosNoValidos, ErrorFicha) as error:
        raise FichaNoValida(M_(
            "«{nombre}» tiene datos no válidos. {error}", nombre=nombre, error=error)) from error
    return Ficha(
        guardada.cabecera, ejercicios, guardada.pagina, guardada.tabla, guardada.semilla)
