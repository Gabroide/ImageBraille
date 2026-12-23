"""Modo matemático de la ventana de textos: el braille de la línea en la que está el cursor."""

import wx

from imabraille.gui.apariencia import GestorApariencia
from imabraille.gui.aula.controles import agregar
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.panel_texto import PanelTexto
from imabraille.i18n import _
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.braille.tratamiento import linea_matematica


def mostrar_formula(panel: PanelTexto, apariencia: GestorApariencia, ancho: int) -> None:
    """Convierte la línea actual de LaTeX y enseña su braille; el texto no cambia."""
    linea = panel.linea_actual()
    if not linea.strip():
        panel.avisar(_("La línea está vacía. Escriba en ella una fórmula en LaTeX."))
        return
    try:
        lineas = linea_matematica(linea, list(Tabla)[panel.tabla.GetSelection()], ancho)
    except ErrorTraduccion as error:
        mostrar_error(panel, _("No se puede convertir"), error)
        return
    with _DialogoFormula(panel, linea.strip(), panel.mostrar(lineas)) as dialogo:
        apariencia.preparar(dialogo)
        dialogo.ShowModal()
    panel.tinta.SetFocus()


class _DialogoFormula(wx.Dialog):
    """La fórmula y su braille, que se puede recorrer y copiar. Escape lo cierra."""

    def __init__(self, padre: wx.Window, linea: str, braille: str) -> None:
        super().__init__(
            padre, title=_("Modo matemático"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        caja = wx.BoxSizer(wx.VERTICAL)
        agregar(
            self, caja, _("&Fórmula:"), wx.TextCtrl, value=linea, size=(480, -1),
            style=wx.TE_READONLY)
        resultado = agregar(
            self, caja, _("&Braille de la fórmula:"), wx.TextCtrl, 1, value=braille,
            size=(480, 120), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP)
        caja.Add(wx.Button(self, wx.ID_CANCEL, _("Cerrar")), 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        resultado.SetFocus()
