"""Controles comunes a los pasos del asistente: panel de un paso, lista y campo con su error."""

from collections.abc import Callable, Sequence
from typing import Any

import wx

from imabraille.nucleo.funciones.definicion import Errores
from imabraille.gui.estadistica.recorrido_estadistica import RecorridoEstadistica
from imabraille.gui.geometria.recorrido_figura import RecorridoFigura
from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.gui.voz import Aviso
from imabraille.i18n import traducir

RecorridoPasos = Recorrido | RecorridoFigura | RecorridoEstadistica


class Campo:
    """Texto con etiqueta y, debajo, su error. `clase` puede ser también `wx.ComboBox`.

    `comprobar` da el error que tenga. Se anuncia al salir del campo, no mientras se escribe.
    """

    def __init__(
        self, panel: "PanelPaso", etiqueta: str, al_escribir: Callable[[], None],
        comprobar: Callable[[], str], clase: type[wx.Window] = wx.TextCtrl, **opciones: Any,
    ) -> None:
        self._panel, self._al_escribir, self._comprobar = panel, al_escribir, comprobar
        self.texto = panel.agregar(etiqueta, clase, **opciones)
        self._etiqueta = self.texto.GetPrevSibling()
        self._aviso = Aviso(panel)
        panel.caja.Add(self._aviso, 0, wx.LEFT | wx.RIGHT, 8)
        self._aviso.Hide()
        self.texto.Bind(wx.EVT_TEXT, self._cambio)
        self.texto.Bind(wx.EVT_KILL_FOCUS, self._al_salir)

    def poner(self, valor: str, etiqueta: str | None = None) -> None:
        """Cambia el contenido sin avisar y quita el error."""
        if etiqueta is not None:
            self._etiqueta.SetLabel(etiqueta)
        self.texto.ChangeValue(valor)
        self.mostrar_error("")

    def mostrar(self, visible: bool) -> None:
        self._etiqueta.Show(visible)
        self.texto.Show(visible)

    def mostrar_error(self, error: str) -> None:
        """Escribe el error junto al campo y lo anuncia. Vacío, lo quita."""
        self._aviso.Show(bool(error))
        self._aviso.avisar("")  # un error repetido también se vuelve a leer
        self._aviso.avisar(error)
        self._panel.recolocar()

    def _cambio(self, _evento: wx.CommandEvent) -> None:
        self._al_escribir()
        if self._aviso.IsShown() and not self._comprobar():
            self.mostrar_error("")

    def _al_salir(self, evento: wx.FocusEvent) -> None:
        evento.Skip()
        wx.CallAfter(self._comprobar_al_salir)

    def _comprobar_al_salir(self) -> None:
        # Si el asistente se ha cerrado, el control destruido por wx vale False.
        if not self.texto or not self.texto.IsShownOnScreen() or self.texto.HasFocus():
            return
        error = traducir(self._comprobar())
        if error != self._aviso.GetLabelText():
            self.mostrar_error(error)


class PanelPaso(wx.Panel):
    """Un paso del asistente. Guarda en `recorrido` lo que se elige, al momento."""

    def __init__(self, padre: wx.Window, recorrido: RecorridoPasos) -> None:
        super().__init__(padre)
        self.recorrido = recorrido
        self.caja = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self.caja)

    def agregar(
        self, texto: str, clase: type[wx.Window], proporcion: int = 0, **opciones: Any
    ) -> Any:
        """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
        etiqueta = wx.StaticText(self, label=texto)
        control = clase(self, **opciones)
        self.caja.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.caja.Add(control, proporcion, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return control

    def casilla(self, texto: str) -> wx.CheckBox:
        """Añade una casilla."""
        control = wx.CheckBox(self, label=texto)
        self.caja.Add(control, 0, wx.ALL, 8)
        return control

    def recolocar(self) -> None:
        """Hace sitio a lo que se acaba de mostrar u ocultar."""
        self.Layout()
        self.GetParent().Layout()
        self.GetParent().FitInside()

    def entrar(self) -> wx.Window:
        """Pone los datos al llegar al paso y devuelve el control que recibe el foco."""
        raise NotImplementedError

    def reescribir(self) -> None:
        """Vuelve a escribir las fórmulas al cambiar entre palabras y signos."""

    def campos_con_clave(self) -> dict[str, Campo]:
        """Campos visibles con la clave que usan los errores."""
        return {}

    def mostrar_errores(self, errores: Errores) -> None:
        """Pone cada error junto a su campo y lleva el foco al primero."""
        con_error = [(c, errores[k]) for k, c in self.campos_con_clave().items() if k in errores]
        if con_error:
            con_error[0][0].texto.SetFocus()
        for campo, error in con_error:
            campo.mostrar_error(error)


class PanelLista(PanelPaso):
    """Paso con una lista y sus botones. `vacia` es el aviso si no hay nada que elegir.

    Las letras A, R y S no valen para los botones: son de Anterior, Ver fórmulas y Siguiente.
    """

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoPasos, avisar: Callable[[str], None],
        etiqueta: str, botones: Sequence[tuple[str, Callable[[], None]]], vacia: str,
    ) -> None:
        super().__init__(padre, recorrido)
        self.avisar, self._vacia = avisar, vacia
        self.lista = self.agregar(etiqueta, wx.ListBox, 1, size=(560, 180))
        self.lista.Bind(wx.EVT_LISTBOX, self._al_elegir)
        self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: self.editar())
        caja = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for texto, accion in botones:
            boton = wx.Button(self, label=texto)
            boton.Bind(wx.EVT_BUTTON, lambda _e, a=accion: a())
            caja.Add(boton, 0, wx.ALL, 4)
        self.caja.Add(caja, 0, wx.EXPAND | wx.ALL, 4)

    def textos(self) -> list[str]:
        """Una línea por elemento."""
        raise NotImplementedError

    def elegido(self) -> int | None:
        """Posición del elemento elegido, o None si no lo hay."""
        raise NotImplementedError

    def elegir(self, indice: int) -> None:
        """Guarda el elemento elegido en la lista."""
        raise NotImplementedError

    def editar(self) -> None:
        """Abre los datos del elemento elegido."""
        raise NotImplementedError

    def entrar(self) -> wx.Window:
        self.poner_lista()
        return self.lista

    def reescribir(self) -> None:
        self.poner_lista()

    def poner_lista(self) -> None:
        """Vuelve a escribir la lista, con el elemento elegido."""
        self.lista.Set(self.textos())
        if self.elegido() is not None:
            self.lista.SetSelection(self.elegido())

    def elegido_o_aviso(self) -> int | None:
        """El elegido; si no lo hay, avisa."""
        if self.elegido() is None:
            self.avisar(self._vacia)
        return self.elegido()

    def _al_elegir(self, _evento: wx.CommandEvent) -> None:
        if self.lista.GetSelection() != wx.NOT_FOUND:
            self.elegir(self.lista.GetSelection())
