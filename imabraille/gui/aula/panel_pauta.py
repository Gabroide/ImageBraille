"""Datos de una pauta en blanco: rango de los ejes, puntos para unir y casillas."""

import wx

from imabraille.gui.aula.controles import agregar
from imabraille.i18n import _, traducir
from imabraille.nucleo.fichas.pautas import Pauta, TipoPauta
from imabraille.nucleo.funciones.definicion import NOMBRES_VENTANA, DatosVentana


class PanelPauta(wx.Panel):
    """Solo se ven los controles del tipo elegido."""

    def __init__(self, padre: wx.Window, pauta: Pauta | None) -> None:
        super().__init__(padre)
        caja = wx.BoxSizer(wx.VERTICAL)
        self._cajas = {}
        ventana = (pauta or Pauta(TipoPauta.EJES)).ventana
        self._ventana: dict[str, wx.TextCtrl] = {}
        ejes = self._cajas[TipoPauta.EJES] = wx.FlexGridSizer(2, 0, 4)
        ejes.AddGrowableCol(0)
        ejes.AddGrowableCol(1)
        for campo, nombre in NOMBRES_VENTANA.items():
            celda = wx.BoxSizer(wx.VERTICAL)
            etiqueta = traducir(nombre)
            if campo.startswith("paso"):
                etiqueta = _("{campo} (vacío, automático)").format(campo=etiqueta)
            self._ventana[campo] = agregar(
                self, celda, f"{etiqueta}:", wx.TextCtrl, value=getattr(ventana, campo))
            ejes.Add(celda, 1, wx.EXPAND)
        unir = self._cajas[TipoPauta.UNIR] = wx.BoxSizer(wx.VERTICAL)
        self.puntos = agregar(
            self, unir, _("&Puntos en su orden, uno por línea (x; y):"), wx.TextCtrl,
            style=wx.TE_MULTILINE, size=(-1, 110),
            value="\n".join("; ".join(p) for p in pauta.puntos) if pauta else "")
        self.cerrada = wx.CheckBox(self, label=_("Unir también el último con el p&rimero"))
        self.cerrada.SetValue(pauta is not None and pauta.cerrada)
        unir.Add(self.cerrada, 0, wx.ALL, 4)
        for parte in self._cajas.values():
            caja.Add(parte, 0, wx.EXPAND)
        self.ejes = wx.CheckBox(self, label=_("Con e&jes"))
        self.ejes.SetValue(pauta is not None and pauta.ejes)
        caja.Add(self.ejes, 0, wx.ALL, 4)
        self.SetSizer(caja)

    def mostrar(self, tipo: TipoPauta | None) -> None:
        """Enseña los controles de ese tipo, o ninguno."""
        self.Show(tipo is not None)
        for suyo, parte in self._cajas.items():
            parte.ShowItems(suyo is tipo)
        self.ejes.Show(tipo in (TipoPauta.CUADRICULA, TipoPauta.UNIR))
        self.Layout()

    def pauta(self, tipo: TipoPauta) -> Pauta:
        """La escrita, con lo que usa ese tipo. Lanza `ErrorFicha`."""
        if tipo is TipoPauta.EJES:
            return Pauta(tipo, DatosVentana(**{
                campo: control.GetValue().strip() for campo, control in self._ventana.items()}))
        if tipo is TipoPauta.CUADRICULA:
            return Pauta(tipo, ejes=self.ejes.GetValue())
        return Pauta(
            tipo, ejes=self.ejes.GetValue(), puntos=leer_puntos(self.puntos.GetValue()),
            cerrada=self.cerrada.GetValue())


def leer_puntos(texto: str) -> tuple[tuple[str, str], ...]:
    """Las dos coordenadas de cada línea, sin comprobar los números."""
    puntos = []
    for linea in filter(str.strip, texto.splitlines()):
        x, _separador, y = linea.partition(";")
        puntos.append((x.strip(), y.strip()))
    return tuple(puntos)
