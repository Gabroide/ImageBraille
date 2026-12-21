"""Modelo de impresora y encuadernación del diálogo de imprimir, con el aviso de experimental."""

from collections.abc import Callable
from dataclasses import replace

import wx

from imabraille.gui.voz import Aviso
from imabraille.i18n import _
from imabraille.impresion.modelos import MODELOS, Encuadernacion, buscar_modelo
from imabraille.nucleo.configuracion import OpcionesImpresion

_CLAVES = list(MODELOS)


def nombre_modelo(clave: str) -> str:
    """«Basic-D V5 (experimental)»: el estado va escrito, no solo en un color."""
    modelo = buscar_modelo(clave)
    return modelo.nombre if modelo.verificado else _("{modelo} (experimental)").format(
        modelo=modelo.nombre)


def aviso_modelo(clave: str) -> str:
    """Qué hacer con un modelo experimental; vacío si está probado en papel."""
    if buscar_modelo(clave).verificado:
        return ""
    return _("Modelo experimental: nadie lo ha probado en papel. Si lo tiene, imprima la "
             "página de calibración y comunique los resultados para quitar esta marca.")


class ControlesModelo:
    """Añade a la caja las listas de modelo y encuadernación y el aviso.

    La encuadernación solo se puede elegir si hay texto: las gráficas van en hojas sueltas.
    """

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, opciones: OpcionesImpresion, con_texto: bool,
        al_cambiar: Callable[[], None],
    ) -> None:
        self._opciones, self._con_texto, self._al_cambiar = opciones, con_texto, al_cambiar
        self._modos: list[Encuadernacion] = []
        self.lista = self._lista(padre, caja, _("Mode&lo de impresora:"),
                                 [nombre_modelo(clave) for clave in _CLAVES])
        self.encuadernar = self._lista(padre, caja, _("Encuadernación del &texto:"), [])
        self.aviso = Aviso(padre)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.lista.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar())
        self.encuadernar.Bind(wx.EVT_CHOICE, lambda _e: self._al_cambiar())
        self.poner(opciones.modelo_de(opciones.cola))

    @staticmethod
    def _lista(padre: wx.Window, caja: wx.Sizer, texto: str, opciones: list[str]) -> wx.Choice:
        """La etiqueta se crea justo antes de su control para que NVDA la lea."""
        caja.Add(wx.StaticText(padre, label=texto), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        lista = wx.Choice(padre, choices=opciones)
        caja.Add(lista, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return lista

    @property
    def clave(self) -> str:
        return _CLAVES[self.lista.GetSelection()]

    @property
    def encuadernacion(self) -> Encuadernacion:
        if not self.encuadernar.IsEnabled():
            return Encuadernacion.NORMAL
        return self._modos[self.encuadernar.GetSelection()]

    def poner(self, clave: str) -> None:
        """Elige el modelo sin avisar; conserva la encuadernación si el modelo la tiene."""
        self.lista.SetSelection(_CLAVES.index(clave))
        self._llenar()
        self.aviso.SetLabelText(aviso_modelo(clave))

    def _llenar(self) -> None:
        anterior = self._opciones.encuadernacion if not self._modos else self.encuadernacion
        self._modos = list(buscar_modelo(self.clave).modos)
        self.encuadernar.Set([_(modo.value) for modo in self._modos])
        self.encuadernar.SetSelection(self._modos.index(anterior) if anterior in self._modos else 0)
        self.encuadernar.Enable(self._con_texto)

    def elegir_cola(self, cola: str) -> None:
        """Al cambiar de impresora, pone el modelo que recuerda esa cola."""
        self.poner(self._opciones.modelo_de(cola))
        self._al_cambiar()

    def _cambiar(self) -> None:
        self._llenar()
        self.aviso.avisar(aviso_modelo(self.clave))
        self._al_cambiar()

    def recordar(self, opciones: OpcionesImpresion, cola: str | None) -> OpcionesImpresion:
        """Opciones con lo elegido; con una cola de Windows, esa cola recuerda el modelo."""
        colas = dict(opciones.modelos_cola)
        if cola:
            colas[cola] = self.clave
        encuadernacion = (
            self.encuadernacion if self.encuadernar.IsEnabled() else opciones.encuadernacion)
        return replace(
            opciones, modelo=self.clave, encuadernacion=encuadernacion, modelos_cola=colas)
