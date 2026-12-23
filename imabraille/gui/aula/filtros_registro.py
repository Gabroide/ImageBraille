"""Filtros del registro de impresiones: fechas, alumno, grupo, asignatura e impresora."""

from collections.abc import Callable, Iterable
from datetime import date

import wx

from imabraille.i18n import _, traducir
from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.aula.filas_registro import Periodo, fechas_de
from imabraille.nucleo.aula.registro import ARCHIVO, Filtros


class FiltrosRegistro(wx.FlexGridSizer):
    """Una lista por filtro y, para «entre dos fechas», las fechas escritas."""

    def __init__(self, padre: wx.Window, al_cambiar: Callable[[], None]) -> None:
        super().__init__(4, 4, 8)
        for columna in (1, 3):
            self.AddGrowableCol(columna, 1)
        self._padre, self._al_cambiar = padre, al_cambiar
        self.periodo = self._agregar(_("&Periodo:"), wx.Choice)
        self.periodo.Set([_(periodo.value) for periodo in Periodo])
        self.periodo.SetSelection(0)
        self.impresora = self._agregar(_("&Impresora:"), wx.Choice)
        self.desde = self._agregar(_("&Desde, por ejemplo 1/9/2026:"), wx.TextCtrl)
        self.hasta = self._agregar(_("&Hasta, por ejemplo 30/6/2027:"), wx.TextCtrl)
        self.alumno = self._agregar(_("A&lumno:"), wx.Choice)
        self.grupo = self._agregar(_("&Grupo:"), wx.Choice)
        self.asignatura = self._agregar(_("A&signatura:"), wx.Choice)
        # De cada lista, el valor que corresponde a cada línea; el primero no filtra.
        self._valores: dict[wx.Choice, list[object]] = {
            lista: [None] for lista in (self.alumno, self.grupo, self.asignatura, self.impresora)}
        self._escrito = ("", "")
        self._activar_fechas()

    def _agregar(self, texto: str, clase: type[wx.Window]) -> wx.Window:
        self.Add(wx.StaticText(self._padre, label=texto), 0, wx.ALIGN_CENTER_VERTICAL)
        if clase is wx.TextCtrl:
            control = clase(self._padre, style=wx.TE_PROCESS_ENTER)
            control.Bind(wx.EVT_TEXT_ENTER, lambda _e: self._al_cambiar())
            control.Bind(wx.EVT_KILL_FOCUS, self._al_salir)
        else:
            control = clase(self._padre)
            control.Bind(wx.EVT_CHOICE, self._al_elegir)
        self.Add(control, 1, wx.EXPAND)
        return control

    def _al_elegir(self, evento: wx.CommandEvent) -> None:
        if evento.GetEventObject() is self.periodo:
            self._activar_fechas()
        self._al_cambiar()

    def _al_salir(self, evento: wx.FocusEvent) -> None:
        """Las fechas se leen al salir del campo, no a medio escribir."""
        evento.Skip()
        if self._fechas() != self._escrito:
            wx.CallAfter(self._al_cambiar)

    def _activar_fechas(self) -> None:
        for control in (self.desde, self.hasta):
            control.Enable(self._periodo() is Periodo.FECHAS)

    def _periodo(self) -> Periodo:
        return list(Periodo)[self.periodo.GetSelection()]

    def _fechas(self) -> tuple[str, str]:
        return self.desde.GetValue(), self.hasta.GetValue()

    def _valor(self, lista: wx.Choice) -> object:
        return self._valores[lista][max(0, lista.GetSelection())]

    def poner(
        self, alumnos: Iterable[Alumno], grupos: Iterable[Grupo], impresoras: Iterable[str]
    ) -> None:
        """Pone al día lo que se puede elegir y conserva lo elegido, si sigue."""
        grupos = list(grupos)
        asignaturas = sorted({grupo.asignatura for grupo in grupos if grupo.asignatura})
        for lista, opciones in (
            (self.alumno, [(a.id, f"{a.nombre}, {a.grupo.nombre}") for a in alumnos]),
            (self.grupo, [(g.id, traducir(g.texto())) for g in grupos]),
            (self.asignatura, [(texto, texto) for texto in asignaturas]),
            (self.impresora, [
                (i, _("archivo") if i == ARCHIVO else i) for i in sorted(set(impresoras))]),
        ):
            nombres = [_("cualquiera"), *(nombre for _valor, nombre in opciones)]
            valores = [None, *(valor for valor, _nombre in opciones)]
            if valores == self._valores[lista] and nombres == lista.GetStrings():
                continue  # sin tocar la lista que se está recorriendo con las flechas
            elegido = self._valor(lista)
            self._valores[lista] = valores
            lista.Set(nombres)
            lista.SetSelection(valores.index(elegido) if elegido in valores else 0)

    def leer(self) -> Filtros:
        """Los filtros elegidos. Lanza `ErrorAula` si una fecha no vale."""
        self._escrito = self._fechas()
        desde, hasta = fechas_de(self._periodo(), date.today(), *self._escrito)
        return Filtros(
            desde, hasta, self._valor(self.alumno), self._valor(self.grupo),
            self._valor(self.asignatura), self._valor(self.impresora))
