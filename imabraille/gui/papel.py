"""Controles de papel, comunes a las opciones de imagen y al documento."""

from collections.abc import Callable

import wx

from imabraille.i18n import _
from imabraille.impresion.modelos import MODELO_PREDETERMINADO
from imabraille.nucleo.pagina import DISTANCIAS_MM, FORMATOS, Pagina


class ControlesPapel:
    """Añade a la caja los controles de papel; `al_cambiar` avisa de lo que elige el usuario."""

    def __init__(
        self, contenedor: wx.Window, caja: wx.Sizer, al_cambiar: Callable[[], None]
    ) -> None:
        self._contenedor, self._caja, self._al_cambiar = contenedor, caja, al_cambiar
        self._cargando = False
        self.formato = self._elegir(_("&Papel:"), list(FORMATOS))
        self.horizontal = self._elegir(_("Ori&entación:"), [_("vertical"), _("horizontal")])
        self._etiqueta(_("&Margen (mm):"))
        self.margen = wx.SpinCtrl(contenedor, min=0, max=50, initial=10)
        self.margen.Bind(wx.EVT_SPINCTRL, self._cambio)
        self.margen.Bind(wx.EVT_TEXT, self._cambio)
        caja.Add(self.margen, 0, wx.EXPAND)
        self.distancia = self._elegir(
            _("Dis&tancia entre puntos (mm):"), [f"{d:g}".replace(".", ",") for d in DISTANCIAS_MM])
        self.poner(Pagina.desde_formato("A4"))

    def _etiqueta(self, texto: str) -> None:
        """Va justo antes de su control para que NVDA la lea."""
        self._caja.Add(wx.StaticText(self._contenedor, label=texto), 0, wx.TOP, 4)

    def _elegir(self, texto: str, opciones: list[str]) -> wx.Choice:
        self._etiqueta(texto)
        control = wx.Choice(self._contenedor, choices=opciones)
        control.Bind(wx.EVT_CHOICE, self._cambio)
        self._caja.Add(control, 0, wx.EXPAND)
        return control

    def _cambio(self, _evento: wx.Event) -> None:
        if not self._cargando:
            self._al_cambiar()

    def pagina(self, modelo: str = MODELO_PREDETERMINADO) -> Pagina:
        """Página elegida. Lanza `PaginaNoValida` si los márgenes o el papel no caben."""
        return Pagina.desde_formato(
            self.formato.GetStringSelection(),
            horizontal=self.horizontal.GetSelection() == 1,
            distancia_mm=DISTANCIAS_MM[self.distancia.GetSelection()],
            margen_mm=float(self.margen.GetValue()),
            modelo=modelo,
        )

    def comprobar(self, pagina: Pagina) -> None:
        """Lanza `ValueError` si los controles no pueden mostrar esta página."""
        formatos = [m for ancho, alto in FORMATOS.values() for m in ((ancho, alto), (alto, ancho))]
        if (pagina.ancho_mm, pagina.alto_mm) not in formatos or pagina.distancia_mm not in DISTANCIAS_MM:
            raise ValueError(_("El papel o la distancia entre puntos no están entre los disponibles."))
        margen = pagina.margen_izquierdo_mm
        otros = (pagina.margen_derecho_mm, pagina.margen_superior_mm, pagina.margen_inferior_mm)
        if any(m != margen for m in otros) or margen != int(margen) or margen > self.margen.GetMax():
            raise ValueError(_("Los márgenes no están entre los disponibles."))

    def poner(self, pagina: Pagina) -> None:
        """Muestra la página sin avisar del cambio."""
        self._cargando = True
        medidas = (pagina.ancho_mm, pagina.alto_mm)
        for nombre, (ancho, alto) in FORMATOS.items():
            if medidas in ((ancho, alto), (alto, ancho)):
                self.formato.SetStringSelection(nombre)
                self.horizontal.SetSelection(int(pagina.ancho_mm > pagina.alto_mm))
        self.margen.SetValue(int(pagina.margen_izquierdo_mm))
        self.distancia.SetSelection(DISTANCIAS_MM.index(pagina.distancia_mm))
        self._cargando = False

    def activar(self, activos: bool) -> None:
        """Permite o impide cambiar el papel."""
        for control in (self.formato, self.horizontal, self.margen, self.distancia):
            control.Enable(activos)
