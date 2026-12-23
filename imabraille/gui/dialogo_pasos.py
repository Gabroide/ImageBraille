"""Diálogo por pasos, común a los asistentes del menú Matemáticas."""

from enum import Enum
from typing import TYPE_CHECKING

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.graficas.controles import PanelPaso, RecorridoPasos
from imabraille.gui.voz import Aviso
from imabraille.i18n import _
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos, Errores
from imabraille.nucleo.funciones.textos import Escritura

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_ANCHO_MIN = 480  # para que el título de cada paso quepa en una línea


class DialogoPasos(wx.Dialog):
    """Un panel por paso de `recorrido`. Termina con `wx.ID_OK` si `terminar` no falla.

    `nombre` es el del asistente, para el título de la ventana. `padre` es la ventana que lo abre,
    si no es la principal.
    """

    con_formulas = True  # si algún paso las tiene y se puede elegir cómo se ven

    def __init__(
        self, principal: "Ventana", nombre: str, recorrido: RecorridoPasos,
        padre: wx.Window | None = None,
    ) -> None:
        super().__init__(
            padre or principal, title=nombre, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.principal, self._apariencia = principal, principal.apariencia
        self._nombre, self.recorrido = nombre, recorrido
        self._titulo = Aviso(self)
        cuerpo = desplazable.ScrolledPanel(self)
        self.paneles = self.crear_paneles(cuerpo)
        pasos = wx.BoxSizer(wx.VERTICAL)
        pasos.SetMinSize(_ANCHO_MIN, 0)
        for panel in self.paneles.values():
            pasos.Add(panel, 1, wx.EXPAND)
            panel.Hide()
        cuerpo.SetSizer(pasos)
        cuerpo.SetupScrolling()
        # Vale para todos los pasos. La etiqueta va justo antes para que NVDA la lea.
        etiqueta = wx.StaticText(self, label=_("Ver fó&rmulas:"))
        self.formulas = wx.Choice(self, choices=[_(e.value) for e in Escritura])
        self.formulas.SetSelection(list(Escritura).index(principal.formulas))
        self.formulas.Bind(wx.EVT_CHOICE, self._cambiar_formulas)
        for control in (etiqueta, self.formulas):
            control.Show(self.con_formulas)
        self._aviso = Aviso(self)
        self.anterior = wx.Button(self, label=_("&Anterior"))
        self.siguiente = wx.Button(self, label=_("&Siguiente"))
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for boton in (self.anterior, self.siguiente, wx.Button(self, wx.ID_CANCEL, _("Cancelar"))):
            botones.Add(boton, 0, wx.ALL, 8)
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(self._titulo, 0, wx.EXPAND | wx.ALL, 8)
        disposicion.Add(cuerpo, 1, wx.EXPAND)
        disposicion.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        disposicion.Add(self.formulas, 0, wx.LEFT | wx.RIGHT, 8)
        disposicion.Add(self._aviso, 0, wx.EXPAND | wx.ALL, 8)
        disposicion.Add(botones, 0, wx.EXPAND)
        self.SetSizer(disposicion)
        self.siguiente.SetDefault()
        self.anterior.Bind(wx.EVT_BUTTON, lambda _e: self.volver())
        self.siguiente.Bind(wx.EVT_BUTTON, lambda _e: self.avanzar())
        self.Bind(wx.EVT_BUTTON, self._cancelar, id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, self._cancelar)
        self._apariencia.preparar(self)
        self.mostrar_paso()
        self.CentreOnParent()

    def crear_paneles(self, cuerpo: wx.Window) -> dict[Enum, PanelPaso]:
        """Los paneles de los pasos, hijos de `cuerpo`."""
        raise NotImplementedError

    def terminar(self) -> None:
        """Prepara el resultado al salir del último paso. Lanza `ErrorDatos`."""
        raise NotImplementedError

    def al_salir(self) -> None:
        """Se llama justo antes de cerrar el diálogo."""

    def avanzar(self) -> None:
        """Paso siguiente o, en el último, fin del asistente."""
        if self.recorrido.ultimo:
            self._terminar()
            return
        errores = self.recorrido.avanzar()
        if errores:
            self._mostrar_errores(errores)
        else:
            self.mostrar_paso()

    def volver(self) -> None:
        """Paso anterior."""
        self.recorrido.volver()
        self.mostrar_paso()

    def _cambiar_formulas(self, _evento: wx.CommandEvent) -> None:
        """Fórmulas con palabras o con signos; se recuerda para la próxima vez."""
        elegida = list(Escritura)[self.formulas.GetSelection()]
        self.principal.formulas = self.recorrido.formulas = elegida
        self.paneles[self.recorrido.paso].reescribir()

    def _terminar(self) -> None:
        try:
            with wx.BusyCursor():
                self.terminar()
        except ErrorDatos as error:
            self._mostrar_errores(error.errores)
            return
        self._cerrar(wx.ID_OK)

    def mostrar_paso(self) -> None:
        """Muestra el paso, lleva el foco a su primer control y anuncia el título."""
        actual = self.paneles[self.recorrido.paso]
        self.avisar("")
        for panel in self.paneles.values():
            panel.Show(panel is actual)
        control = actual.entrar()
        self._apariencia.ajustar_tamano(self)
        actual.recolocar()
        control.SetFocus()
        self.al_dia()

    def al_dia(self) -> None:
        """Título y botones del paso."""
        titulo = self.recorrido.titulo()
        self.SetTitle(f"{titulo} - {self._nombre}")
        self._titulo.avisar(titulo)
        self.anterior.Enable(self.recorrido.puede_volver)
        self.siguiente.SetLabel(_("&Terminar") if self.recorrido.ultimo else _("&Siguiente"))
        self.Layout()

    def _mostrar_errores(self, errores: Errores) -> None:
        self.paneles[self.recorrido.paso].mostrar_errores(errores)
        self.avisar(errores.get(GENERAL, ""))

    def avisar(self, texto: str) -> None:
        """Muestra y anuncia un aviso del paso."""
        if not self:  # aviso pendiente de un asistente ya cerrado
            return
        self._aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self._aviso.avisar(texto)
        self._aviso.Wrap(self.GetClientSize().width - 16)
        self.Layout()

    def _cancelar(self, _evento: wx.Event) -> None:
        if not self.recorrido.empezado or wx.MessageBox(
            _("Se perderá lo que ha escrito. ¿Salir del asistente?"), _("Confirmar"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self,
        ) == wx.YES:
            self._cerrar(wx.ID_CANCEL)

    def _cerrar(self, resultado: int) -> None:
        self.al_salir()
        self.EndModal(resultado)
