"""Ventana de un gráfico estadístico terminado y apertura de los guardados."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.ventana_dibujo import VentanaDibujo
from imabraille.i18n import _, traducir
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.estadistica.entrada import describir_datos
from imabraille.nucleo.estadistica.estado import (
    EstadoEstadistica, GraficoTerminado, terminar_grafico,
)
from imabraille.nucleo.estadistica.informe import componer_grafico
from imabraille.nucleo.malla import MallaPuntos

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class VentanaEstadistica(VentanaDibujo):
    """`ruta` es la del proyecto del que se ha abierto, o None si el gráfico es nuevo."""

    terminado = _("terminado")

    def __init__(
        self, principal: "Ventana", terminado: GraficoTerminado, ruta: Path | None = None
    ) -> None:
        estado, dibujo = terminado.estado, terminado.dibujo
        super().__init__(
            principal, _("gráfico"), _(estado.grafico.tipo.value), estado, dibujo.malla,
            dibujo.origen, dibujo.avisos, ruta)
        self._grafico = terminado
        self.SetStatusText(traducir(describir_datos(dibujo.datos)), 1)
        self.poner_barra({})
        principal.apariencia.preparar(self)

    def rehacer(self, estado: EstadoEstadistica) -> "VentanaEstadistica":
        return VentanaEstadistica(self._principal, terminar_grafico(estado), self._ruta)

    def componer(self, malla: MallaPuntos) -> list[PaginaBraille]:
        estado = self._grafico.estado
        return componer_grafico(
            replace(self._grafico.dibujo, malla=malla), estado.tabla, con_tabla=estado.con_tabla)


def abrir_grafico(
    principal: "Ventana", estado: EstadoEstadistica, ruta: Path | None,
    entrada: Entrada | None = None,
) -> None:
    """Dibuja un gráfico guardado y lo muestra en su ventana."""
    try:
        with wx.BusyCursor():
            terminado = terminar_grafico(estado)
    except ValueError as error:
        mostrar_error(principal, _("No se puede abrir el gráfico"), error)
        return
    VentanaEstadistica(principal, terminado, ruta).mostrar(entrada=entrada)
