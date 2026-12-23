"""Cabecera, tabla braille y papel de una ficha."""

from datetime import date

import wx

from imabraille.gui.aula.controles import agregar
from imabraille.gui.papel import ControlesPapel
from imabraille.i18n import _
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.pagina import Pagina


class ControlesCabecera:
    """Añade los controles a la caja. `pagina` y `tabla` son las de una ficha nueva."""

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, ficha: Ficha | None, pagina: Pagina, tabla: Tabla
    ) -> None:
        izquierda, derecha = wx.BoxSizer(wx.VERTICAL), wx.BoxSizer(wx.VERTICAL)
        cabecera = ficha.cabecera if ficha else None
        self._campos = []
        for etiqueta, campo, nuevo in (
            (_("Tít&ulo:"), "titulo", ""), (_("A&signatura:"), "asignatura", ""),
            (_("Cu&rso:"), "curso", ""), (_("&Fecha:"), "fecha", f"{date.today():%d/%m/%Y}"),
        ):
            valor = nuevo if cabecera is None else getattr(cabecera, campo)
            self._campos.append(agregar(padre, izquierda, etiqueta, wx.TextCtrl, value=valor))
        self.titulo: wx.TextCtrl = self._campos[0]
        self.tabla = agregar(
            padre, izquierda, _("Tabla braille, si no es para un alumno:"), wx.Choice,
            choices=[_(t.nombre) for t in Tabla])
        self.tabla.SetSelection(list(Tabla).index(ficha.tabla if ficha else tabla))
        self.papel = ControlesPapel(padre, derecha, lambda: None)
        self.papel.poner(ficha.pagina if ficha else pagina)
        columnas = wx.BoxSizer(wx.HORIZONTAL)
        columnas.Add(izquierda, 1, wx.EXPAND | wx.RIGHT, 12)
        columnas.Add(derecha, 1, wx.EXPAND)
        caja.Add(columnas, 0, wx.EXPAND | wx.ALL, 4)

    def estado(self) -> tuple[object, ...]:
        """Lo elegido, sin comprobar, para saber si ha cambiado."""
        papel = self.papel
        return (
            *(campo.GetValue() for campo in self._campos),
            *(lista.GetSelection() for lista in (
                self.tabla, papel.formato, papel.horizontal, papel.distancia)),
            papel.margen.GetValue())

    def ficha(self, ejercicios: tuple[Ejercicio, ...], semilla: int) -> Ficha:
        """La ficha con esos ejercicios. Lanza `ErrorFicha` o `PaginaNoValida`."""
        return Ficha(
            Cabecera(*(campo.GetValue() for campo in self._campos)), ejercicios,
            self.papel.pagina(), list(Tabla)[self.tabla.GetSelection()], semilla)
