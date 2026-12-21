"""Elección de un color por su nombre o con el selector de colores de Windows."""

from collections.abc import Callable

import wx

from imabraille.i18n import _
from imabraille.nucleo.apariencia import COLORES


class SelectorColor:
    """Lista con nombres de colores y botón «Otro color». No se comunica solo por color."""

    def __init__(
        self, padre: wx.Window, nombre: str, sin_color: str, al_cambiar: Callable[[], None]
    ) -> None:
        """`sin_color` es el texto de la primera opción, que vale None."""
        self._nombre = nombre
        self._al_cambiar = al_cambiar
        self._valores: list[str | None] = [None, *COLORES.values()]
        self._fijos = len(self._valores)
        self.lista = wx.Choice(padre, choices=[sin_color, *(_(color) for color in COLORES)])
        self.boton = wx.Button(padre, label=_("Otro color para {elemento}…").format(elemento=nombre))
        self.lista.Bind(wx.EVT_CHOICE, lambda _e: al_cambiar())
        self.boton.Bind(wx.EVT_BUTTON, self._otro)

    def valor(self) -> str | None:
        return self._valores[self.lista.GetSelection()]

    def poner(self, color: str | None) -> None:
        """Elige el color; si no tiene nombre, lo añade al final como personalizado."""
        if color not in self._valores:
            if len(self._valores) > self._fijos:
                self._valores.pop()
                self.lista.Delete(self._fijos)
            rojo, verde, azul = wx.Colour(color).Get(includeAlpha=False)
            self._valores.append(color)
            self.lista.Append(_("personalizado: rojo {rojo}, verde {verde}, azul {azul}").format(
                rojo=rojo, verde=verde, azul=azul))
        self.lista.SetSelection(self._valores.index(color))

    def _otro(self, _evento: wx.CommandEvent) -> None:
        datos = wx.ColourData()
        datos.SetChooseFull(True)
        if self.valor() is not None:
            datos.SetColour(wx.Colour(self.valor()))
        with wx.ColourDialog(self.boton, datos) as dialogo:
            dialogo.SetTitle(_("Color para {elemento}").format(elemento=self._nombre))
            if dialogo.ShowModal() != wx.ID_OK:
                return
            elegido = dialogo.GetColourData().GetColour()
        self.poner(elegido.GetAsString(wx.C2S_HTML_SYNTAX).upper())
        self._al_cambiar()
