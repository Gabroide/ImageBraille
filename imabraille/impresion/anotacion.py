"""Único punto en el que se anota, en el registro de impresiones, lo que se imprime o exporta."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from imabraille.i18n import M_, Mensaje
from imabraille.impresion.canales import Canal, CanalColaWindows, CanalTCP
from imabraille.impresion.decodificador import TrabajoDecodificado, decodificar
from imabraille.nucleo.aula.base_datos import conectar
from imabraille.nucleo.aula.registro import ARCHIVO, Entrega, Procedencia, anotar_entrega
from imabraille.nucleo.configuracion import cargar_configuracion, ruta_configuracion
from imabraille.nucleo.documento_braille import PaginaTexto
from imabraille.nucleo.errores import anotar


@dataclass(frozen=True)
class Recuento:
    """Hojas, caras impresas y puntos de todas las copias."""

    hojas: int = 0
    caras: int = 0
    puntos: int = 0


def contar(trabajos: Sequence[bytes]) -> Recuento:
    """Lo que gastan los trabajos, contado en los propios bytes como en el resumen de doble cara."""
    unicos = {datos: _contar(decodificar(datos)) for datos in set(trabajos)}
    partes = [unicos[datos] for datos in trabajos]
    return Recuento(
        sum(p.hojas for p in partes), sum(p.caras for p in partes), sum(p.puntos for p in partes))


def _contar(trabajo: TrabajoDecodificado) -> Recuento:
    puntos = [
        sum(mascara.bit_count() for linea in hoja.lineas for mascara in linea)
        if isinstance(hoja, PaginaTexto) else int(hoja.sum()) for hoja in trabajo.paginas]
    hojas = caras = len(puntos)
    if trabajo.doble_cara:
        hojas = (hojas + 1) // 2
        caras -= puntos[1::2].count(0)  # reversos en blanco
    return Recuento(hojas * trabajo.copias, caras * trabajo.copias, sum(puntos) * trabajo.copias)


def registrar(
    trabajos: Sequence[bytes], procedencia: Procedencia, modelo: str,
    canal: Canal | None = None, copias: int = 1,
) -> Mensaje | None:
    """Anota lo que se acaba de entregar por el `canal`, o de guardar en un archivo si no lo hay.

    No lanza errores, porque el trabajo ya está entregado: van al registro de errores y se
    devuelve el aviso para el usuario.
    """
    try:
        recuento = contar(trabajos)
        entrega = Entrega(
            procedencia, b"".join(trabajos), _impresora(canal), modelo, recuento.hojas,
            recuento.caras, copias, recuento.puntos)
        con_copia = cargar_configuracion(ruta_configuracion()).registro.copias
        with conectar() as base:
            anotar_entrega(base, entrega, datetime.now(), con_copia)
    except Exception as error:  # noqa: BLE001 - anotar nunca puede impedir la impresión
        anotar("No se pudo anotar en el registro de impresiones", error)
        return M_(
            "El trabajo se ha entregado, pero no se ha podido anotar en el registro de "
            "impresiones. Los detalles están en el registro de errores del programa.")
    return None


def _impresora(canal: Canal | None) -> str:
    if isinstance(canal, CanalColaWindows):
        return canal.cola
    if isinstance(canal, CanalTCP):
        return f"{canal.equipo}:{canal.puerto}"
    return ARCHIVO
