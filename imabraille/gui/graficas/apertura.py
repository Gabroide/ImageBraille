"""Apertura de una gráfica guardada: repite el estudio en un hilo y la muestra en su ventana."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.graficas.ventana_grafica import VentanaGrafica
from imabraille.gui.tarea import Tarea
from imabraille.i18n import _
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.funciones.estado import EstadoGrafica, GraficaTerminada, terminar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def abrir_grafica(
    principal: "Ventana", estado: EstadoGrafica, ruta: Path | None, entrada: Entrada | None = None
) -> None:
    """Avisa del comienzo y vuelve enseguida; la ventana aparece al terminar el cálculo."""
    def mostrar(terminada: GraficaTerminada) -> None:
        if principal:  # una ventana ya destruida por wx vale False
            VentanaGrafica(principal, terminada, ruta).mostrar(entrada=entrada)

    def fallar(error: Exception) -> None:
        anotar("Error al abrir una gráfica guardada", error)
        if principal:
            mostrar_error(principal, _("No se puede abrir la gráfica"), error)

    principal.avisar(
        _("Abriendo {archivo}. Calculando el estudio; puede tardar unos segundos.").format(
            archivo=_("gráfica") if ruta is None else ruta.name))
    Tarea(terminar, lambda: None, mostrar, fallar, wx.CallAfter, espera=0).pedir(estado)
