"""Diálogo «Idioma» del menú Accesibilidad, y reinicio para cambiar el de la interfaz."""

import os
import subprocess
import sys
from typing import TYPE_CHECKING

import wx

from imabraille.gui.apariencia import GestorApariencia
from imabraille.i18n import IDIOMAS, SISTEMA, _, codigo_de, idioma_interfaz
from imabraille.nucleo.braille.tablas import IGUAL_QUE_TABLA, Tabla, elegir_contenidos
from imabraille.nucleo.configuracion import OpcionesIdioma

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def traducir_controles_wx() -> None:
    """Pone los textos propios de wx en el idioma de la interfaz."""
    traducciones = wx.Translations()
    wx.Translations.Set(traducciones)
    codigo = idioma_interfaz()
    traducciones.SetLanguage("gl_ES" if codigo == "gl" else codigo)  # el nombre de su catálogo en wx
    traducciones.AddStdCatalog()


def elegir_idioma(padre: wx.Window, principal: "Ventana") -> None:
    """Muestra el diálogo, recuerda lo elegido y ofrece reiniciar si cambia la interfaz."""
    with DialogoIdioma(padre, principal.apariencia, principal.archivo.idiomas) as dialogo:
        if dialogo.ShowModal() != wx.ID_OK:
            return
        elegidas = dialogo.elegidas()
    principal.archivo.idiomas = elegidas
    elegir_contenidos(elegidas.contenidos)
    principal.archivo.guardar_configuracion()
    if codigo_de(elegidas.interfaz) == idioma_interfaz():
        return
    pregunta = _("El idioma de la interfaz cambiará al reiniciar el programa. ¿Reiniciar ahora?")
    if wx.MessageBox(pregunta, _("Idioma"), wx.YES_NO | wx.ICON_QUESTION, padre) == wx.YES:
        _reiniciar(principal)


def _reiniciar(principal: "Ventana") -> None:
    """Cierra el programa, si el usuario no lo cancela al guardar los cambios, y abre otro."""
    if not principal.Close():
        return
    orden = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "imabraille"]
    # La variable hace que el ejecutable arranque como un programa nuevo, no como proceso auxiliar.
    subprocess.Popen(orden, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})


class DialogoIdioma(wx.Dialog):
    """Idioma de la interfaz, el de los textos que se imprimen y la tabla braille inicial."""

    def __init__(
        self, padre: wx.Window, gestor: GestorApariencia, opciones: OpcionesIdioma
    ) -> None:
        super().__init__(
            padre, title=_("Idioma"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        idiomas = {codigo: _(nombre) for codigo, nombre in IDIOMAS.items()}
        self._interfaz = {SISTEMA: _("El de Windows"), **idiomas}
        self._contenidos = {IGUAL_QUE_TABLA: _("El de la tabla braille"), **idiomas}
        self._columna = wx.FlexGridSizer(2, 4, 8)
        self.interfaz = self._lista(
            _("Idioma de la &interfaz (cambia al reiniciar):"),
            list(self._interfaz.values()), list(self._interfaz).index(opciones.interfaz))
        self.contenidos = self._lista(
            _("Idioma de los &textos que se imprimen:"),
            list(self._contenidos.values()), list(self._contenidos).index(opciones.contenidos))
        self.tabla = self._lista(
            _("Tabla &braille para los trabajos nuevos:"),
            [tabla.nombre for tabla in Tabla], list(Tabla).index(opciones.tabla))
        botones = wx.StdDialogButtonSizer()
        botones.AddButton(wx.Button(self, wx.ID_OK, _("Aceptar")))
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        principal = wx.BoxSizer(wx.VERTICAL)
        principal.Add(self._columna, 0, wx.ALL, 8)
        principal.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(principal)
        gestor.preparar(self)
        self.CentreOnParent()
        self.interfaz.SetFocus()

    def _lista(self, texto: str, opciones: list[str], elegida: int) -> wx.Choice:
        # La etiqueta, justo antes de su control para que NVDA la lea.
        etiqueta = wx.StaticText(self, label=texto)
        self._columna.Add(etiqueta, 0, wx.ALIGN_CENTER_VERTICAL)
        control = wx.Choice(self, choices=opciones)
        control.SetSelection(elegida)
        self._columna.Add(control, 0, wx.EXPAND)
        return control

    def elegidas(self) -> OpcionesIdioma:
        """Opciones que indican los controles."""
        return OpcionesIdioma(
            list(self._interfaz)[self.interfaz.GetSelection()],
            list(self._contenidos)[self.contenidos.GetSelection()],
            list(Tabla)[self.tabla.GetSelection()])
