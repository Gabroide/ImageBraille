"""Envío de los trabajos de un diálogo: su canal, los archivos que ya existen y la entrega."""

from collections.abc import Sequence

import wx

from imabraille.gui.errores import texto_inesperado
from imabraille.i18n import _
from imabraille.impresion.canales import Canal, CanalArchivo, ErrorEnvio
from imabraille.nucleo.errores import anotar


def canales_de_trabajos(canal: Canal, trabajos: int) -> list[Canal]:
    """Canal de cada trabajo. En archivo, cada uno va en el suyo: «nombre-1.prn»…"""
    if trabajos == 1 or not isinstance(canal, CanalArchivo):
        return [canal] * trabajos
    cifras, ruta = len(str(trabajos)), canal.ruta
    return [
        CanalArchivo(ruta.with_name(f"{ruta.stem}-{numero:0{cifras}}{ruta.suffix}"))
        for numero in range(1, trabajos + 1)
    ]


def confirmar_sustituir(padre: wx.Window, canales: Sequence[Canal]) -> bool:
    """Pregunta si alguno de los archivos ya existe."""
    existentes = [c.ruta.name for c in canales if isinstance(c, CanalArchivo) and c.ruta.exists()]
    if not existentes:
        return True
    pregunta = _("Ya existe: {archivos}. ¿Sustituir?").format(archivos=", ".join(existentes))
    estilo = wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING
    return wx.MessageBox(pregunta, _("Confirmar"), estilo, padre) == wx.YES


def entregar(canales: Sequence[Canal], trabajos: Sequence[bytes], nombre: str) -> str | None:
    """Envía los trabajos en orden y para si uno falla. Devuelve el error para el usuario."""
    error, entregados = None, 0
    try:
        for canal, datos in zip(canales, trabajos):
            canal.enviar(datos, nombre)
            entregados += 1
    except ErrorEnvio as fallo:
        error = str(fallo)
    except Exception as fallo:  # noqa: BLE001 - se anota y se avisa al usuario
        anotar("Error no previsto al enviar", fallo)
        error = texto_inesperado()
    if error is not None and entregados:
        error = (
            _("Se entregaron {entregados} de {total} trabajos; los demás no. "
              "Si vuelve a enviar, se repiten todos. {error}").format(
                entregados=entregados, total=len(trabajos), error=error))
    return error
