"""Diálogo «Repartir en varias hojas»: número de hojas o escala, solapamiento y añadidos."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import confirmar_perder_edicion, mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.hojas.ajustes import (
    ESCALA_MAX, ESCALA_MIN, AjustesHojas, OpcionesMontaje, pagina_del_dibujo,
)
from imabraille.nucleo.hojas.division import MAX_HOJAS, SOLAPE_MAX_MM, ErrorHojas
from imabraille.nucleo.hojas.recorrido import resumir
from imabraille.nucleo.pagina import Pagina

if TYPE_CHECKING:
    from imabraille.gui.apariencia import GestorApariencia

_ESCALA_INICIAL = 150


class DialogoHojas(wx.Dialog):
    """Al aceptar, `ajustes` tiene lo elegido, que se puede repartir en ese papel."""

    def __init__(self, padre: wx.Window, ajustes: AjustesHojas, hoja: Pagina) -> None:
        super().__init__(padre, title=_("Repartir en varias hojas"))
        self.ajustes, self._hoja = ajustes, hoja
        caja = self._caja = wx.BoxSizer(wx.VERTICAL)
        # Cada etiqueta se crea justo antes de su control para que NVDA la lea.
        self._etiqueta(_("&Repartir según:"))
        self.modo = wx.Choice(self, choices=[_("el número de hojas"), _("la escala")])
        self.modo.SetSelection(0 if ajustes.escala_pct is None else 1)
        caja.Add(self.modo, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self.filas = self._numero(_("&Filas de hojas:"), 1, MAX_HOJAS, ajustes.filas)
        self.columnas = self._numero(_("Col&umnas de hojas:"), 1, MAX_HOJAS, ajustes.columnas)
        self.escala = self._numero(
            _("&Escala, en % del tamaño en una hoja:"), ESCALA_MIN, ESCALA_MAX,
            ajustes.escala_pct or _ESCALA_INICIAL)
        self.solape = self._numero(
            _("&Solapamiento para pegar (mm):"), 0, int(SOLAPE_MAX_MM), round(ajustes.solape_mm))
        opciones = ajustes.opciones
        self.marcas = self._casilla(_("&Marcas de unión"), opciones.marcas)
        self.numeros = self._casilla(_("&Número en cada hoja"), opciones.numeros)
        self.guia = self._casilla(_("Hoja &guía con el dibujo completo"), opciones.guia)
        self.resumen = Aviso(self)
        self.resumen.SetMinSize(self.FromDIP(wx.Size(420, 70)))
        caja.Add(self.resumen, 0, wx.EXPAND | wx.ALL, 8)
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.modo.Bind(wx.EVT_CHOICE, self._cambiar)
        self.Bind(wx.EVT_SPINCTRL, self._cambiar)
        self.Bind(wx.EVT_CHECKBOX, self._cambiar)
        self.Bind(wx.EVT_BUTTON, self._al_aceptar, id=wx.ID_OK)
        self._activar()
        self._resumir()
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.modo.SetFocus()

    def _etiqueta(self, texto: str) -> None:
        self._caja.Add(wx.StaticText(self, label=texto), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)

    def _numero(self, texto: str, minimo: int, maximo: int, valor: int) -> wx.SpinCtrl:
        self._etiqueta(texto)
        campo = wx.SpinCtrl(self, min=minimo, max=maximo, initial=valor)
        self._caja.Add(campo, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return campo

    def _casilla(self, texto: str, marcada: bool) -> wx.CheckBox:
        casilla = wx.CheckBox(self, label=texto)
        casilla.SetValue(marcada)
        self._caja.Add(casilla, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        return casilla

    def _leer(self) -> AjustesHojas:
        """Lo que hay en los controles. Lanza `ErrorHojas`."""
        por_escala = self.modo.GetSelection() == 1
        return AjustesHojas(
            self.ajustes.ancho_mm, self.ajustes.alto_mm,
            self.escala.GetValue() if por_escala else None, self.filas.GetValue(),
            self.columnas.GetValue(), float(self.solape.GetValue()),
            OpcionesMontaje(
                self.marcas.GetValue(), self.numeros.GetValue(), self.guia.GetValue()))

    def _activar(self) -> None:
        por_escala = self.modo.GetSelection() == 1
        self.escala.Enable(por_escala)
        for campo in (self.filas, self.columnas):
            campo.Enable(not por_escala)

    def _resumir(self) -> None:
        try:
            self.resumen.avisar(resumir(self._leer(), self._hoja))
        except ErrorHojas as error:
            self.resumen.avisar(traducir(error))

    def _cambiar(self, _evento: wx.CommandEvent) -> None:
        self._activar()
        self._resumir()

    def _al_aceptar(self, _evento: wx.CommandEvent) -> None:
        try:
            ajustes = self._leer()
            resumir(ajustes, self._hoja)  # comprueba que se puede repartir así
        except ErrorHojas as error:
            mostrar_error(self, _("No se puede repartir así"), error)
            return
        self.ajustes = ajustes
        self.EndModal(wx.ID_OK)


def elegir_hojas(
    padre: wx.Window, apariencia: "GestorApariencia", actuales: AjustesHojas | None,
    tamano: tuple[float, float], hoja: Pagina, edicion: CapaEdicion,
) -> tuple[AjustesHojas | None, bool] | None:
    """Reparto elegido, None si es en una sola hoja, y si hay que dibujar otra vez.

    `tamano` es el del dibujo en una hoja. Devuelve None si no hay nada que cambiar o el usuario
    prefiere conservar los puntos editados, que solo se pierden al dibujar otra vez.
    """
    with DialogoHojas(padre, actuales or AjustesHojas(*tamano), hoja) as dialogo:
        apariencia.preparar(dialogo)
        if dialogo.ShowModal() != wx.ID_OK:
            return None
        nuevos: AjustesHojas | None = dialogo.ajustes
    if nuevos.pagina(hoja).cuadricula.hojas == 1:
        nuevos = None
    if nuevos == actuales:
        return None
    cambia = pagina_del_dibujo(hoja, nuevos) != pagina_del_dibujo(hoja, actuales)
    if cambia and not confirmar_perder_edicion(padre, edicion):
        return None
    return nuevos, cambia
