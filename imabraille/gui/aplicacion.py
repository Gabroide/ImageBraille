"""Arranque de la interfaz gráfica."""

import wx

from imabraille.gui.aula.preferencias_registro import aplicar_conservacion
from imabraille.gui.dialogo_idioma import traducir_controles_wx
from imabraille.gui.errores import mostrar_inesperado, vigilar_errores
from imabraille.gui.ventana import Ventana
from imabraille.nucleo.errores import anotar


def abrir() -> int:
    """Abre la interfaz gráfica y espera a que se cierre."""
    aplicacion = wx.App()
    traducir_controles_wx()
    vigilar_errores()
    try:
        ventana = Ventana(aplicacion)
    except Exception as error:  # noqa: BLE001 - se anota y se avisa al usuario
        anotar("No se pudo abrir la ventana", error)
        mostrar_inesperado()
        return 1
    ventana.Show()
    aplicar_conservacion(ventana)
    aplicacion.MainLoop()
    return 0
