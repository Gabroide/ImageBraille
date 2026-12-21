"""Diálogo «Opciones de sonido» de la ventana de una gráfica."""

import wx

from imabraille.gui.apariencia import GestorApariencia
from imabraille.i18n import _
from imabraille.nucleo.sonido.opciones import (
    AGUDO_MAX,
    AGUDO_MIN,
    DURACION_MAX,
    DURACION_MIN,
    GRAVE_MAX,
    GRAVE_MIN,
    VOLUMEN_MAX,
    VOLUMEN_MIN,
    OpcionesSonido,
)


def elegir_sonido(
    padre: wx.Window, gestor: GestorApariencia, opciones: OpcionesSonido
) -> OpcionesSonido | None:
    """Opciones elegidas, o None si se cancela."""
    with DialogoSonido(padre, gestor, opciones) as dialogo:
        return dialogo.elegidas() if dialogo.ShowModal() == wx.ID_OK else None


class DialogoSonido(wx.Dialog):
    """Duración, frecuencias, volumen, eventos y tono de cada paso."""

    def __init__(
        self, padre: wx.Window, gestor: GestorApariencia, opciones: OpcionesSonido
    ) -> None:
        super().__init__(
            padre, title=_("Opciones de sonido"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._columna = wx.FlexGridSizer(2, 4, 8)
        self.duracion = self._numero(
            _("&Duración del barrido"), _("segundos"), DURACION_MIN, DURACION_MAX, opciones.duracion_s)
        self.grave = self._numero(
            _("Frecuencia más &grave, en la y mínima"), "Hz", GRAVE_MIN, GRAVE_MAX, opciones.grave_hz)
        self.agudo = self._numero(
            _("Frecuencia más &aguda, en la y máxima"), "Hz", AGUDO_MIN, AGUDO_MAX, opciones.agudo_hz)
        self.volumen = self._numero(
            _("&Volumen"), "%", VOLUMEN_MIN, VOLUMEN_MAX, opciones.volumen_pct)
        self.eventos = wx.CheckBox(
            self, label=_("&Señalar cruces del eje x, extremos y discontinuidades"))
        self.eventos.SetValue(opciones.eventos)
        self.pasos = wx.CheckBox(self, label=_("&Tono en cada paso de la exploración"))
        self.pasos.SetValue(opciones.pasos)
        botones = wx.StdDialogButtonSizer()
        botones.AddButton(wx.Button(self, wx.ID_OK, _("Aceptar")))
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        principal = wx.BoxSizer(wx.VERTICAL)
        principal.Add(self._columna, 0, wx.ALL, 8)
        principal.Add(self.eventos, 0, wx.ALL, 8)
        principal.Add(self.pasos, 0, wx.ALL, 8)
        principal.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(principal)
        gestor.preparar(self)
        self.CentreOnParent()
        self.duracion.SetFocus()

    def _numero(
        self, texto: str, unidad: str, minimo: int, maximo: int, valor: int
    ) -> wx.SpinCtrl:
        # La etiqueta, justo antes de su control para que NVDA la lea.
        etiqueta = wx.StaticText(self, label=_(
            "{texto} ({minimo} a {maximo} {unidad}):").format(
                texto=texto, minimo=minimo, maximo=maximo, unidad=unidad))
        self._columna.Add(etiqueta, 0, wx.ALIGN_CENTER_VERTICAL)
        control = wx.SpinCtrl(self, min=minimo, max=maximo, initial=valor)
        self._columna.Add(control, 0, wx.EXPAND)
        return control

    def elegidas(self) -> OpcionesSonido:
        """Opciones que indican los controles."""
        return OpcionesSonido(
            self.duracion.GetValue(), self.grave.GetValue(), self.agudo.GetValue(),
            self.volumen.GetValue(), self.eventos.GetValue(), self.pasos.GetValue())
