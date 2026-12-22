"""Teclas y paneles comunes a varias ventanas."""

from collections.abc import Sequence

import wx


def es_intro(evento: wx.KeyEvent) -> bool:
    """Si es Intro, sin otras teclas."""
    return not evento.HasAnyModifiers() and evento.GetKeyCode() in (
        wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


def cambiar_panel(paneles: Sequence[wx.Window], sentido: int) -> wx.Window:
    """Lleva el foco al panel siguiente (1) o al anterior (-1), en círculo, y lo devuelve."""
    enfocado = wx.Window.FindFocus()
    actual = next((
        n for n, p in enumerate(paneles)
        if enfocado is not None and (enfocado is p or p.IsDescendant(enfocado))), 0)
    panel = paneles[(actual + sentido) % len(paneles)]
    panel.SetFocus()
    return panel
