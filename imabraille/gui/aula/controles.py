"""Piezas comunes a las ventanas de fichas: controles con etiqueta, botones y listas."""

from collections.abc import Callable, Sequence
from typing import Any

import wx

from imabraille.gui.teclas import es_intro
from imabraille.i18n import _


def agregar(
    padre: wx.Window, caja: wx.Sizer, etiqueta: str, clase: type[wx.Window], proporcion: int = 0,
    **opciones: Any,
) -> Any:
    """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
    caja.Add(wx.StaticText(padre, label=etiqueta), 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
    control = clase(padre, **opciones)
    caja.Add(control, proporcion, wx.EXPAND | wx.LEFT | wx.RIGHT, 4)
    return control


def boton(
    padre: wx.Window, caja: wx.Sizer, texto: str, accion: Callable[[], object]
) -> wx.Button:
    """Botón que llama a `accion`."""
    nuevo = wx.Button(padre, label=texto)
    nuevo.Bind(wx.EVT_BUTTON, lambda _e: accion())
    caja.Add(nuevo, 0, wx.ALL, 4)
    return nuevo


def botones_aceptar(
    dialogo: wx.Dialog, caja: wx.Sizer, aceptar: Callable[[], object]
) -> None:
    """Aceptar, que llama a `aceptar`, y Cancelar."""
    botones = wx.StdDialogButtonSizer()
    principal = wx.Button(dialogo, wx.ID_OK, _("Aceptar"))
    botones.AddButton(principal)
    botones.AddButton(wx.Button(dialogo, wx.ID_CANCEL, _("Cancelar")))
    botones.Realize()
    caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
    principal.SetDefault()
    dialogo.Bind(wx.EVT_BUTTON, lambda _e: aceptar(), id=wx.ID_OK)


class Lista:
    """Lista con sus botones. Entrar edita, Supr elimina y Alt con las flechas mueve."""

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, etiqueta: str, alto: int, editar: Callable[[], None],
        eliminar: Callable[[], None] | None = None, mover: Callable[[int], None] | None = None,
    ) -> None:
        self._editar, self._eliminar, self._mover = editar, eliminar, mover
        self.control = agregar(padre, caja, etiqueta, wx.ListBox, 1, size=(560, alto))
        self.control.Bind(wx.EVT_CHAR_HOOK, self._tecla)
        self.control.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: editar())

    @property
    def elegido(self) -> int | None:
        """Posición del elemento elegido."""
        indice = self.control.GetSelection()
        return None if indice == wx.NOT_FOUND else indice

    def poner(self, textos: Sequence[str], elegido: int | None = None) -> None:
        """Escribe las filas y elige esa o la más cercana."""
        if elegido is None:
            elegido = self.elegido or 0
        self.control.Set(list(textos))
        if textos:
            self.control.SetSelection(min(elegido, len(textos) - 1))

    def _tecla(self, evento: wx.KeyEvent) -> None:
        tecla = evento.GetKeyCode()
        if es_intro(evento):
            self._editar()
        elif tecla == wx.WXK_DELETE and self._eliminar and not evento.HasAnyModifiers():
            self._eliminar()
        elif tecla in (wx.WXK_UP, wx.WXK_DOWN) and self._mover and (
            evento.GetModifiers() == wx.MOD_ALT):
            self._mover(-1 if tecla == wx.WXK_UP else 1)
        else:
            evento.Skip()
