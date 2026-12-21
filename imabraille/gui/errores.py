"""Aviso de errores inesperados: diálogo comprensible y traza en el registro."""

import sys
import threading
from types import TracebackType

import wx

from imabraille.i18n import _
from imabraille.nucleo.configuracion import ruta_registro
from imabraille.nucleo.errores import anotar

_mostrando = False


def texto_inesperado() -> str:
    """Qué ha pasado, qué hacer y dónde están los detalles."""
    return (
        _("Ha ocurrido un error inesperado y la última acción puede no haberse completado.\n\n"
          "Guarde el proyecto con otro nombre y reinicie ImaBraille. Si se repite, envíe "
          "este archivo a quien mantiene el programa:\n{archivo}").format(archivo=ruta_registro())
    )


def mostrar_inesperado() -> None:
    """Muestra el aviso; si ya hay uno abierto no abre otro."""
    global _mostrando
    if _mostrando:
        return
    _mostrando = True
    try:
        wx.MessageBox(texto_inesperado(), _("Error inesperado"), wx.OK | wx.ICON_ERROR)
    finally:
        _mostrando = False


def vigilar_errores() -> None:
    """Captura los errores que nadie trata, en la interfaz y en los hilos."""

    def en_gui(
        tipo: type[BaseException], error: BaseException, _traza: TracebackType | None
    ) -> None:
        if issubclass(tipo, KeyboardInterrupt):
            return
        anotar("Error no previsto", error)
        wx.CallAfter(mostrar_inesperado)

    def en_hilo(datos: threading.ExceptHookArgs) -> None:
        if datos.exc_value is not None:
            anotar("Error no previsto en un hilo", datos.exc_value)
            wx.CallAfter(mostrar_inesperado)

    sys.excepthook = en_gui
    threading.excepthook = en_hilo
