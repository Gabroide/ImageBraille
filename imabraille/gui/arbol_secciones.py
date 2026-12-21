"""Árbol de apartados con sus frases, que se pueden copiar."""

from collections.abc import Callable, Sequence

import wx

from imabraille.i18n import _
from imabraille.nucleo.funciones.informe import Seccion, como_texto

# Apartado y los que lleva dentro.
Nodo = tuple[Seccion, tuple[Seccion, ...]]

ETIQUETA = _("(Control+C copia el apartado; Control+Mayúsculas+C, todo)")


class ArbolSecciones(wx.TreeCtrl):
    """`avisar` anuncia lo que se copia. `todo` es el nombre del conjunto: «todo el estudio»."""

    def __init__(self, padre: wx.Window, avisar: Callable[[str], None], todo: str) -> None:
        super().__init__(
            padre, size=(620, 340), style=wx.TR_HIDE_ROOT | wx.TR_HAS_BUTTONS
            | wx.TR_LINES_AT_ROOT | wx.TR_SINGLE | wx.BORDER_SIMPLE)
        self._avisar, self._todo = avisar, todo
        self._nodos: Sequence[Nodo] = ()
        self.Bind(wx.EVT_KEY_DOWN, self._tecla)

    def poner(self, nodos: Sequence[Nodo]) -> None:
        """Sustituye el contenido y elige el primer apartado."""
        self._nodos = nodos
        self.DeleteAllItems()
        raiz = self.AddRoot("")
        for seccion, dentro in nodos:
            nodo = self._poner_seccion(raiz, seccion, (seccion, *dentro))
            for apartado in dentro:
                self._poner_seccion(nodo, apartado, (apartado,))
        self._elegir_primero()

    def poner_mensaje(self, mensaje: str) -> None:
        """Deja solo un texto, que no se puede copiar."""
        self._nodos = ()
        self.DeleteAllItems()
        self.AppendItem(self.AddRoot(""), mensaje)
        self._elegir_primero()

    def _poner_seccion(
        self, padre: wx.TreeItemId, seccion: Seccion, copia: tuple[Seccion, ...]
    ) -> wx.TreeItemId:
        """Nodo con sus frases. Lleva como dato lo que se copia con Control+C."""
        nodo = self.AppendItem(padre, seccion.titulo, data=copia)
        for frase in seccion.frases:
            self.AppendItem(nodo, frase)
        return nodo

    def _elegir_primero(self) -> None:
        self.SelectItem(self.GetFirstChild(self.GetRootItem())[0])

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() != ord("C") or not evento.ControlDown() or evento.AltDown():
            evento.Skip()
        elif not self._nodos:
            self._avisar(_("Todavía no hay nada que copiar."))
        elif evento.ShiftDown():
            todo = tuple(s for seccion, dentro in self._nodos for s in (seccion, *dentro))
            self.copiar(todo, _("Copiado {que}.").format(que=self._todo))
        else:
            secciones = self.apartado()
            self.copiar(secciones, _("Copiado el apartado {titulo}.").format(
                titulo=secciones[0].titulo))

    def apartado(self) -> tuple[Seccion, ...]:
        """El apartado elegido, o el de la frase elegida; en una función, todos los suyos."""
        nodo = self.GetSelection()
        return self.GetItemData(nodo) or self.GetItemData(
            self.GetItemParent(nodo))

    def copiar(self, secciones: tuple[Seccion, ...], aviso: str) -> None:
        """Copia los apartados como texto y lo anuncia."""
        if not wx.TheClipboard.Open():
            self._avisar(_("No se pudo copiar: otro programa usa el portapapeles."))
            return
        wx.TheClipboard.SetData(wx.TextDataObject(como_texto(secciones)))
        wx.TheClipboard.Flush()  # sigue disponible al cerrar el programa
        wx.TheClipboard.Close()
        self._avisar(aviso)
