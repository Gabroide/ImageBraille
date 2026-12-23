"""Paquetes `.imabiblio`: ZIP con entradas de la biblioteca para llevarlas a otro centro."""

import io
import json
import zipfile
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import MN_, M_, Mensaje, unir
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.serializacion import escribir_seguro

from .almacen import ENTRADA_JSON, MINIATURA, TRABAJO, Almacen
from .contenido import leer
from .entrada import Entrada, ErrorBiblioteca, es_id, escribir_entrada, leer_entrada

EXTENSION = ".imabiblio"
VERSION = 1
_PAQUETE_JSON = "paquete.json"


@dataclass(frozen=True)
class Importacion:
    """Entradas añadidas y las que ya estaban, que no se tocan."""

    importadas: tuple[Entrada, ...]
    repetidas: tuple[Entrada, ...]

    def resumen(self) -> Mensaje:
        """«2 entradas importadas. Ya estaban en la biblioteca y no se han cambiado: Mapa.»"""
        frases = [MN_(
            "{n} entrada importada.", "{n} entradas importadas.", len(self.importadas))]
        if self.repetidas:
            frases.append(M_(
                "Ya estaban en la biblioteca y no se han cambiado: {titulos}.",
                titulos=", ".join(e.datos.titulo for e in self.repetidas)))
        return unir(frases)


def exportar(almacen: Almacen, entradas: Sequence[Entrada], ruta: Path) -> None:
    """Guarda las entradas en un paquete. Lanza `ErrorBiblioteca`."""
    if not entradas:
        raise ErrorBiblioteca(M_("Elija al menos una entrada para el paquete."))
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr(_PAQUETE_JSON, json.dumps(
            {"version": VERSION, "entradas": [e.id for e in entradas]}, indent=1))
        for entrada in entradas:
            archivo.writestr(f"{entrada.id}/{ENTRADA_JSON}", escribir_entrada(entrada))
            archivo.writestr(
                f"{entrada.id}/{TRABAJO[entrada.tipo]}", almacen.leer_trabajo(entrada))
            archivo.writestr(f"{entrada.id}/{MINIATURA}", almacen.leer_miniatura(entrada))
    try:
        escribir_seguro(ruta, memoria.getvalue())
    except OSError as error:
        raise ErrorBiblioteca(M_(
            "No se puede guardar «{ruta}». {causa}",
            ruta=ruta, causa=explicar_archivo(error))) from error


def importar(almacen: Almacen, ruta: Path) -> Importacion:
    """Añade las entradas del paquete con sus identificadores y salta las que ya están.

    Antes de añadir ninguna las comprueba todas. Lanza `ErrorBiblioteca`.
    """
    importadas, repetidas = [], []
    for entrada, trabajo, miniatura in _leer_paquete(ruta):
        nueva = almacen.incorporar(entrada, trabajo, miniatura)
        (importadas if nueva else repetidas).append(entrada)
    return Importacion(tuple(importadas), tuple(repetidas))


def _leer_paquete(ruta: Path) -> list[tuple[Entrada, bytes, bytes]]:
    try:
        with zipfile.ZipFile(ruta) as archivo:
            return [_leer_una(archivo, id_) for id_ in _ids(archivo, ruta.name)]
    except OSError as error:
        raise ErrorBiblioteca(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error
    except ErrorBiblioteca:
        raise
    except (zipfile.BadZipFile, zlib.error, KeyError, EOFError, ValueError, RuntimeError) as error:
        raise ErrorBiblioteca(M_(
            "«{nombre}» está dañado o no es un paquete de la biblioteca de ImaBraille. "
            "Pida que se lo envíen de nuevo.", nombre=ruta.name)) from error


def _ids(archivo: zipfile.ZipFile, nombre: str) -> list[str]:
    """Lanza `ValueError` si `paquete.json` no es válido."""
    contenido = json.loads(archivo.read(_PAQUETE_JSON).decode("utf-8"))
    version = contenido.get("version") if isinstance(contenido, dict) else None
    if type(version) is int and version > VERSION:
        raise ErrorBiblioteca(M_(
            "«{nombre}» se guardó con una versión más nueva de ImaBraille. "
            "Actualice el programa para abrirlo.", nombre=nombre))
    ids = contenido.get("entradas") if version == VERSION else None
    if not isinstance(ids, list) or not all(isinstance(i, str) and es_id(i) for i in ids):
        raise ValueError(_PAQUETE_JSON)
    return list(dict.fromkeys(ids))


def _leer_una(archivo: zipfile.ZipFile, id_: str) -> tuple[Entrada, bytes, bytes]:
    entrada = leer_entrada(archivo.read(f"{id_}/{ENTRADA_JSON}"), id_)
    trabajo = archivo.read(f"{id_}/{TRABAJO[entrada.tipo]}")
    leer(entrada.tipo, trabajo, entrada.datos.titulo)  # no se guarda uno que no se podría abrir
    return entrada, trabajo, archivo.read(f"{id_}/{MINIATURA}")
