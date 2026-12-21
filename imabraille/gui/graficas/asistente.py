"""Asistente del menú Matemáticas: de la función a la gráfica táctil, paso a paso."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogo_pasos import DialogoPasos
from imabraille.gui.graficas.controles import PanelPaso
from imabraille.gui.graficas.paso_estudio import PanelEstudio
from imabraille.gui.graficas.paso_funciones import PanelFunciones
from imabraille.gui.graficas.paso_ventana import PanelVentana
from imabraille.gui.graficas.pasos_funcion import PanelParametros, PanelTipo, PanelTramos
from imabraille.gui.graficas.pasos_regiones import PanelRegion, PanelRegiones
from imabraille.gui.graficas.recorrido import Paso, Recorrido
from imabraille.gui.graficas.ventana_grafica import VentanaGrafica
from imabraille.i18n import _
from imabraille.nucleo.funciones.estado import GraficaTerminada

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def nueva_grafica(principal: "Ventana") -> None:
    """Abre el asistente y, si se termina, la gráfica en su ventana."""
    with Asistente(principal) as asistente:
        if asistente.ShowModal() != wx.ID_OK:
            return
        terminada = asistente.terminada
    VentanaGrafica(principal, terminada).mostrar()


class Asistente(DialogoPasos):
    """Termina con `wx.ID_OK` y la gráfica en `terminada`."""

    def __init__(self, principal: "Ventana") -> None:
        self.terminada: GraficaTerminada | None = None
        super().__init__(principal, _("Nueva gráfica"), Recorrido(principal.formulas))

    def crear_paneles(self, cuerpo: wx.Window) -> dict[Paso, PanelPaso]:
        recorrido, pagina = self.recorrido, self.principal.pagina
        comunes = (cuerpo, recorrido, self.mostrar_paso, self.avisar)
        self._estudio = PanelEstudio(cuerpo, recorrido, pagina, self.avisar)
        self._ventana = PanelVentana(
            cuerpo, recorrido, pagina, self.principal.archivo.idiomas.tabla)
        return {
            Paso.TIPO: PanelTipo(cuerpo, recorrido, self.al_dia),
            Paso.PARAMETROS: PanelParametros(cuerpo, recorrido),
            Paso.TRAMOS: PanelTramos(*comunes),
            Paso.FUNCIONES: PanelFunciones(*comunes),
            Paso.ESTUDIO: self._estudio,
            Paso.REGIONES: PanelRegiones(*comunes),
            Paso.REGION: PanelRegion(cuerpo, recorrido),
            Paso.VENTANA: self._ventana,
        }

    def terminar(self) -> None:
        self.terminada = self._ventana.terminar()

    def al_salir(self) -> None:
        self._estudio.tarea.cancelar()
