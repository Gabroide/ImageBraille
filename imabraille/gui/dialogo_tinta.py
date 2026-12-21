"""Diálogo «Copia en tinta»: tamaño, imagen, espejo y medidas de la calibración."""

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.i18n import _
from imabraille.impresion.modelos import buscar_modelo
from imabraille.impresion.tinta_pdf import AVISO_SIN_CALIBRAR
from imabraille.nucleo.ajustes_tinta import AjustesTinta, Calibracion, ModoTinta


def leer_calibracion(izquierda: str, arriba: str) -> Calibracion | None:
    """Medidas escritas, con coma o punto; None si las dos están vacías. Lanza `ValueError`."""
    textos = [texto.strip().replace(",", ".") for texto in (izquierda, arriba)]
    if not any(textos):
        return None
    try:
        medidas = [float(texto) for texto in textos]
    except ValueError:
        raise ValueError(
            _("Escriba las dos distancias en milímetros, por ejemplo 10,5, o deje las dos vacías.")
        ) from None
    return Calibracion(*medidas)


class DialogoTinta(wx.Dialog):
    """Al aceptar, `ajustes` tiene lo elegido. Las medidas son las del `modelo` de impresora."""

    def __init__(self, padre: wx.Window, ajustes: AjustesTinta, modelo: str) -> None:
        super().__init__(
            padre, title=_("Copia en tinta"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ajustes, self._modelo = ajustes, modelo
        caja = self._caja = wx.BoxSizer(wx.VERTICAL)
        # Cada etiqueta se crea justo antes de su control para que NVDA la lea.
        self._etiqueta(_("&Tamaño de las páginas:"))
        self.modo = wx.Choice(self, choices=[_(modo.value) for modo in ModoTinta])
        self.modo.SetSelection(list(ModoTinta).index(ajustes.modo))
        caja.Add(self.modo, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self.imagen = self._casilla(_("&Imagen original atenuada debajo de los puntos"), ajustes.imagen)
        self.espejo = self._casilla(_("&Espejo, para revisar la hoja por el reverso"), ajustes.espejo)
        self._etiqueta(
            _("Medidas de la página de calibración en la {modelo}, solo para el tamaño real. "
              "Déjelas vacías si no las ha tomado.").format(modelo=buscar_modelo(modelo).nombre)
            + " " + _(AVISO_SIN_CALIBRAR)).Wrap(440)
        medidas = ajustes.calibracion(modelo)
        self.izquierda = self._medida(
            _("Del borde i&zquierdo al primer punto (mm):"), medidas and medidas.izquierda_mm)
        self.arriba = self._medida(
            _("Del borde &superior al primer punto (mm):"), medidas and medidas.arriba_mm)
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.Bind(wx.EVT_BUTTON, self._al_aceptar, id=wx.ID_OK)
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.modo.SetFocus()

    def _etiqueta(self, texto: str) -> wx.StaticText:
        etiqueta = wx.StaticText(self, label=texto)
        self._caja.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        return etiqueta

    def _casilla(self, texto: str, marcada: bool) -> wx.CheckBox:
        casilla = wx.CheckBox(self, label=texto)
        casilla.SetValue(marcada)
        self._caja.Add(casilla, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        return casilla

    def _medida(self, texto: str, valor: float | None) -> wx.TextCtrl:
        self._etiqueta(texto)
        campo = wx.TextCtrl(self, value="" if valor is None else f"{valor:g}".replace(".", ","))
        self._caja.Add(campo, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return campo

    def _al_aceptar(self, _evento: wx.Event) -> None:
        try:
            calibracion = leer_calibracion(self.izquierda.GetValue(), self.arriba.GetValue())
        except ValueError as error:
            mostrar_error(self, _("Medidas no válidas"), error)
            self.izquierda.SetFocus()
            return
        self.ajustes = AjustesTinta(
            list(ModoTinta)[self.modo.GetSelection()], self.espejo.GetValue(),
            self.imagen.GetValue(), self.ajustes.calibraciones,
        ).con_calibracion(self._modelo, calibracion)
        self.EndModal(wx.ID_OK)
