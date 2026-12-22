"""Orden `lote`: convierte las imágenes y los documentos de una carpeta."""

import argparse
import signal
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from imabraille.impresion.exportadores import FORMATOS_LOTE, Formato
from imabraille.nucleo.filtros import buscar_preajuste
from imabraille.nucleo.informe_lote import Avance
from imabraille.nucleo.lotes import Lote, OpcionesLote, buscar_archivos, ejecutar
from imabraille.nucleo.pagina import DISTANCIAS_MM, FORMATOS, Pagina
from imabraille.orden_grafica import TABLAS

_MICRO = "micro"  # su extensión también es `.pdf`
_FORMATOS = {
    _MICRO if formato is Formato.MICROCAPSULADO else formato.extension.lstrip("."): formato
    for formato in FORMATOS_LOTE}


def anadir_lote(ordenes: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    """Añade la orden al analizador de argumentos."""
    lote = ordenes.add_parser(
        "lote", help="convierte las imágenes y los documentos de una carpeta",
        description="Código de salida: 0 si todo fue bien, 1 si falló algún archivo y 2 si se "
        "canceló con Ctrl+C o no pudo empezar.")
    lote.add_argument("carpeta", type=Path)
    lote.add_argument("--subcarpetas", action="store_true", help="incluye las subcarpetas")
    lote.add_argument(
        "--preajuste", default="dibujo",
        help="dibujo, diagrama, mapa o fotografia (basta el principio del nombre)")
    lote.add_argument("--papel", choices=sorted(FORMATOS), default="A4")
    lote.add_argument(
        "--distancia", type=float, choices=DISTANCIAS_MM, default=2.0,
        help="distancia entre puntos en mm")
    lote.add_argument(
        "--tabla", choices=TABLAS, default="espanol", help="tabla braille de los documentos")
    lote.add_argument(
        "--formato", choices=_FORMATOS, default="ibe",
        help="pdf es la copia en tinta y micro, el PDF para papel microcapsulado")
    lote.add_argument("--salida", type=Path, required=True, help="carpeta de salida")


def orden_lote(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    """Devuelve 0 si todo fue bien, 1 si falló algún archivo y 2 si se canceló."""
    opciones = OpcionesLote(
        Pagina.desde_formato(argumentos.papel, distancia_mm=argumentos.distancia),
        buscar_preajuste(argumentos.preajuste).nombre, TABLAS[argumentos.tabla],
        _FORMATOS[argumentos.formato])
    archivos = buscar_archivos(argumentos.carpeta, argumentos.subcarpetas)
    # Un nombre con signos que la consola no tiene no debe parar el lote.
    sys.stdout.reconfigure(errors="replace")
    cancelar = threading.Event()
    anterior = signal.signal(signal.SIGINT, lambda *_: cancelar.set())
    try:
        informe = ejecutar(
            Lote(archivos, opciones, argumentos.salida), _escribir_avance, cancelar.is_set)
    finally:
        signal.signal(signal.SIGINT, anterior)
    print(informe.resumen())
    if informe.ruta is not None:
        print(f"Informe guardado en {informe.ruta}.")
    if informe.cancelado:
        return 2
    return 1 if informe.errores else 0


def _escribir_avance(avance: Avance) -> None:
    if avance.resultado is not None:
        print(avance.texto(), flush=True)
