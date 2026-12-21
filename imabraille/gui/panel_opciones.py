"""Opciones de papel, preajuste, detección y filtros con controles nativos."""

from collections.abc import Callable

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.papel import ControlesPapel
from imabraille.i18n import _
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro, Preajuste, Situacion
from imabraille.nucleo.linea import Color, Orientacion
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral
from imabraille.nucleo.trazado import ModoDeteccion

_MODOS = {
    ModoDeteccion.TRAZOS: _("trazos (línea central)"),
    ModoDeteccion.BORDES: _("bordes (contorno de figuras)"),
    ModoDeteccion.BORDES_CANNY: _("bordes con Canny (fotografías)"),
}
_UMBRALES = {Umbral.OTSU: _("automático (Otsu)"), Umbral.ADAPTATIVO: _("adaptativo"), Umbral.MANUAL: _("manual")}
_INVERTIR = {None: _("automático"), True: _("sí"), False: _("no")}
_SUAVIZADOS = (0, 3, 5, 7, 9)


class PanelOpciones(desplazable.ScrolledPanel):
    """Avisa con `al_cambiar(True)` si cambia la página y `al_cambiar(False)` si no."""

    def __init__(self, padre: wx.Window, al_cambiar: Callable[[bool], None]) -> None:
        super().__init__(padre, name=_("Panel de opciones"))
        self._al_cambiar = al_cambiar
        self._cargando = False
        principal = wx.BoxSizer(wx.VERTICAL)

        caja = self._caja(principal, _("Papel"))
        self.papel = ControlesPapel(caja.GetStaticBox(), caja, lambda: al_cambiar(True))

        caja = self._caja(principal, _("Preajuste"))
        self.preajuste = self._elegir(caja, _("P&reajuste:"), [_(n) for n in PREAJUSTES])

        caja = self._caja(principal, _("Detección"))
        self.modo = self._elegir(caja, _("M&odo de detección:"), list(_MODOS.values()))
        self.umbral = self._elegir(caja, _("&Umbral:"), list(_UMBRALES.values()))
        self.umbral_manual = self._numero(caja, _("Valor del umbral manual (0 a 255):"), 0, 255, 128)
        self.invertir = self._elegir(caja, _("&Invertir colores:"), list(_INVERTIR.values()))
        self.suavizado = self._elegir(
            caja, _("&Suavizado (px):"), [_("sin suavizado")] + [str(s) for s in _SUAVIZADOS[1:]]
        )

        caja = self._caja(principal, _("Filtros"))
        self.longitud = self._decimal(caja, _("&Longitud mínima (mm):"), 0, 500, 0.5)
        self.grosor_min = self._numero(caja, _("&Grosor mínimo (px, 0 sin límite):"), 0, 500, 0)
        self.grosor_max = self._numero(caja, _("Grosor má&ximo (px, 0 sin límite):"), 0, 500, 0)
        self.contraste = self._numero(caja, _("&Contraste mínimo (0 a 100):"), 0, 100, 0)
        self.situacion = self._elegir(caja, _("Sit&uación:"), [_(s.value) for s in Situacion])
        self.tolerancia = self._decimal(caja, _("Simplificación (tolerancia en mm):"), 0, 5, 0.1)
        self.orientaciones = self._casillas(
            principal, _("Orientaciones"), [_(o.value) for o in Orientacion])
        self.colores = self._casillas(principal, _("Colores"), [_(c.value) for c in Color])

        self.SetSizer(principal)
        self.SetupScrolling(scroll_x=False)
        self.preajuste.Bind(wx.EVT_CHOICE, lambda _e: self.aplicar_preajuste(self._preajuste()))
        self.aplicar_preajuste(self._preajuste())

    # Construcción: cada StaticText va justo antes de su control para que NVDA lo lea.
    def _caja(self, principal: wx.Sizer, titulo: str) -> wx.StaticBoxSizer:
        caja = wx.StaticBoxSizer(wx.VERTICAL, self, titulo)
        principal.Add(caja, 0, wx.EXPAND | wx.ALL, 4)
        return caja

    def _etiqueta(self, caja: wx.StaticBoxSizer, texto: str) -> None:
        caja.Add(wx.StaticText(caja.GetStaticBox(), label=texto), 0, wx.TOP, 4)

    def _elegir(self, caja: wx.StaticBoxSizer, texto: str, opciones: list[str]) -> wx.Choice:
        self._etiqueta(caja, texto)
        control = wx.Choice(caja.GetStaticBox(), choices=opciones)
        control.SetSelection(0)
        control.Bind(wx.EVT_CHOICE, self._cambio)
        caja.Add(control, 0, wx.EXPAND)
        return control

    def _numero(self, caja: wx.StaticBoxSizer, texto: str, minimo: int, maximo: int, valor: int) -> wx.SpinCtrl:
        self._etiqueta(caja, texto)
        control = wx.SpinCtrl(caja.GetStaticBox(), min=minimo, max=maximo, initial=valor)
        control.Bind(wx.EVT_SPINCTRL, self._cambio)
        control.Bind(wx.EVT_TEXT, self._cambio)
        caja.Add(control, 0, wx.EXPAND)
        return control

    def _decimal(self, caja: wx.StaticBoxSizer, texto: str, minimo: float, maximo: float, paso: float) -> wx.SpinCtrlDouble:
        self._etiqueta(caja, texto)
        control = wx.SpinCtrlDouble(caja.GetStaticBox(), min=minimo, max=maximo, inc=paso)
        control.SetDigits(1)
        control.Bind(wx.EVT_SPINCTRLDOUBLE, self._cambio)
        control.Bind(wx.EVT_TEXT, self._cambio)
        caja.Add(control, 0, wx.EXPAND)
        return control

    def _casillas(self, principal: wx.Sizer, titulo: str, nombres: list[str]) -> list[wx.CheckBox]:
        caja = self._caja(principal, titulo)
        casillas = []
        for nombre in nombres:
            casilla = wx.CheckBox(caja.GetStaticBox(), label=nombre)
            casilla.Bind(wx.EVT_CHECKBOX, self._cambio)
            caja.Add(casilla, 0, wx.TOP, 2)
            casillas.append(casilla)
        return casillas

    def _cambio(self, _evento: wx.Event) -> None:
        if not self._cargando:
            self._al_cambiar(False)

    def _preajuste(self) -> Preajuste:
        return list(PREAJUSTES.values())[self.preajuste.GetSelection()]

    # Lectura de opciones.
    def pagina(self) -> Pagina:
        """Página elegida. Lanza `PaginaNoValida` si los márgenes no caben."""
        return self.papel.pagina()

    def preproceso(self) -> OpcionesPreproceso:
        return OpcionesPreproceso(
            suavizado_px=_SUAVIZADOS[self.suavizado.GetSelection()],
            invertir=list(_INVERTIR)[self.invertir.GetSelection()],
            umbral=list(_UMBRALES)[self.umbral.GetSelection()],
            umbral_manual=self.umbral_manual.GetValue(),
        )

    def filtro(self) -> OpcionesFiltro:
        """Filtros elegidos. Lanza `ValueError` si el grosor mínimo supera al máximo."""
        return OpcionesFiltro(
            modo=list(_MODOS)[self.modo.GetSelection()],
            longitud_min_mm=self.longitud.GetValue(),
            grosor_min_px=self.grosor_min.GetValue() or None,
            grosor_max_px=self.grosor_max.GetValue() or None,
            contraste_min=float(self.contraste.GetValue()),
            orientaciones=frozenset(
                o for o, c in zip(Orientacion, self.orientaciones) if c.GetValue()
            ),
            colores=frozenset(o for o, c in zip(Color, self.colores) if c.GetValue()),
            situacion=list(Situacion)[self.situacion.GetSelection()],
            tolerancia_mm=self.tolerancia.GetValue(),
        )

    # Escritura de opciones sin avisar de cambios.
    def aplicar_preajuste(self, preajuste: Preajuste) -> None:
        """Pone en los controles las opciones del preajuste y avisa una sola vez."""
        self._cargando = True
        pre, fil = preajuste.preproceso, preajuste.filtro
        self.suavizado.SetSelection(_SUAVIZADOS.index(pre.suavizado_px))
        self.invertir.SetSelection(list(_INVERTIR).index(pre.invertir))
        self.umbral.SetSelection(list(_UMBRALES).index(pre.umbral))
        self.umbral_manual.SetValue(pre.umbral_manual)
        self.modo.SetSelection(list(_MODOS).index(fil.modo))
        self.longitud.SetValue(fil.longitud_min_mm)
        self.grosor_min.SetValue(int(fil.grosor_min_px or 0))
        self.grosor_max.SetValue(int(fil.grosor_max_px or 0))
        self.contraste.SetValue(int(fil.contraste_min))
        self.situacion.SetSelection(list(Situacion).index(fil.situacion))
        self.tolerancia.SetValue(fil.tolerancia_mm)
        for orientacion, casilla in zip(Orientacion, self.orientaciones):
            casilla.SetValue(orientacion in fil.orientaciones)
        for color, casilla in zip(Color, self.colores):
            casilla.SetValue(color in fil.colores)
        self._cargando = False
        self._al_cambiar(False)

    def comprobar(self, pagina: Pagina, preproceso: OpcionesPreproceso) -> None:
        """Lanza `ValueError` si los controles no pueden mostrar estas opciones."""
        self.papel.comprobar(pagina)
        if preproceso.suavizado_px not in _SUAVIZADOS:
            raise ValueError(_("El suavizado no está entre los disponibles."))
