"""Ventana de una figura terminada y apertura de las guardadas."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.ventana_dibujo import VentanaDibujo
from imabraille.i18n import _, interfaz
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.funciones.descripcion import enumerar
from imabraille.nucleo.funciones.numeros import escribir_aproximado
from imabraille.nucleo.geometria.estado import EstadoFigura, FiguraTerminada, terminar_figura
from imabraille.nucleo.geometria.informe import componer_figura
from imabraille.nucleo.geometria.textos import nombrar_todos
from imabraille.nucleo.malla import MallaPuntos

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_MAX_NOMBRES = 3  # en el título


class VentanaFigura(VentanaDibujo):
    """`ruta` es la del proyecto del que se ha abierto, o None si la figura es nueva."""

    def __init__(
        self, principal: "Ventana", terminada: FiguraTerminada, ruta: Path | None = None
    ) -> None:
        dibujo = terminada.dibujo
        nombres = nombrar_todos(dibujo.figura.elementos, interfaz())
        if len(nombres) > _MAX_NOMBRES:
            resto = _("{n} más").format(n=len(nombres) - _MAX_NOMBRES + 1)
            nombres = [*nombres[:_MAX_NOMBRES - 1], resto]
        super().__init__(
            principal, _("figura"), enumerar(nombres, interfaz()), terminada.estado,
            dibujo.malla, dibujo.origen, dibujo.avisos, ruta)
        self._terminada = terminada
        escala = (
            _("Escala ajustada a la página: 1 unidad mide {mm} mm")
            if dibujo.figura.mm_por_unidad is None else _("Escala real: 1 unidad mide {mm} mm"))
        self.SetStatusText(
            escala.format(mm=escribir_aproximado(dibujo.escala.mm_por_unidad_x)), 1)
        self.poner_barra({})
        principal.apariencia.preparar(self)

    def rehacer(self, estado: EstadoFigura) -> "VentanaFigura":
        return VentanaFigura(self._principal, terminar_figura(estado), self._ruta)

    def componer(self, malla: MallaPuntos) -> list[PaginaBraille]:
        t = self._terminada
        return componer_figura(replace(t.dibujo, malla=malla), t.estado.tabla)


def abrir_figura(
    principal: "Ventana", estado: EstadoFigura, ruta: Path | None, entrada: Entrada | None = None
) -> None:
    """Dibuja una figura guardada y la muestra en su ventana."""
    try:
        with wx.BusyCursor():
            terminada = terminar_figura(estado)
    except (ValueError, ErrorTraduccion) as error:
        mostrar_error(principal, _("No se puede abrir la figura"), error)
        return
    VentanaFigura(principal, terminada, ruta).mostrar(entrada=entrada)
