"""Confirmación y envío de una reimpresión: resumen, impresora y entrega en un hilo."""

import threading
from datetime import date
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.controles import agregar
from imabraille.gui.dialogo_imprimir import TIPOS_PRN
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.envio import canales_de_trabajos, confirmar_sustituir, entregar
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.canales import Canal, CanalArchivo, ErrorEnvio, listar_colas
from imabraille.impresion.reimpresion import Reimpresion, aviso_de_modelo, destinos
from imabraille.nucleo.fichas.generacion import limpiar_nombre

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class DialogoReimprimir(wx.Dialog):
    """Termina con `wx.ID_OK` si se entregó. No se cierra a mitad de un envío."""

    def __init__(self, padre: wx.Window, principal: "Ventana", reimpresion: Reimpresion) -> None:
        super().__init__(padre, title=_("Reimprimir"))
        self._reimpresion = reimpresion
        self._nombre = limpiar_nombre(reimpresion.anotacion.titulo)
        self._opciones = principal.salida.opciones
        self._enviando = False
        error_colas = ""
        try:
            colas = listar_colas()
        except ErrorEnvio as error:
            colas, error_colas = [], str(error)
        impresora = reimpresion.anotacion.impresora
        self._destinos, elegido, esta = destinos(colas, self._opciones, impresora)
        self._falta = " ".join(filter(None, (error_colas, "" if esta else _(
            "La impresora de aquella vez, «{impresora}», ya no está: compruebe la elegida.").format(
                impresora=impresora))))
        caja = wx.BoxSizer(wx.VERTICAL)
        resumen = agregar(
            self, caja, _("&Resumen:"), wx.TextCtrl, 1, size=(560, 170),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        resumen.ChangeValue(traducir(reimpresion.resumen(date.today())))
        self.impresora = agregar(self, caja, _("&Impresora:"), wx.Choice, choices=[
            _("archivo .prn") if d.canal is None else d.nombre for d in self._destinos])
        self.impresora.SetSelection(elegido)
        self.aviso = Aviso(self)
        self.aviso.SetMinSize(self.FromDIP(wx.Size(560, 50)))
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones = wx.StdDialogButtonSizer()
        self.enviar = wx.Button(self, wx.ID_OK, _("Reim&primir"))
        botones.AddButton(self.enviar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(caja)
        self.enviar.SetDefault()
        principal.apariencia.preparar(self)
        self.CentreOnParent()
        self._avisar()
        self.impresora.Bind(wx.EVT_CHOICE, lambda _e: self._avisar())
        self.Bind(wx.EVT_BUTTON, lambda _e: self._enviar(), id=wx.ID_OK)
        self.Bind(wx.EVT_BUTTON, lambda _e: self._cancelar(), id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, lambda _e: self._cancelar())
        resumen.SetFocus()

    def _avisar(self) -> None:
        """Dice si falta la impresora de aquella vez o si la elegida es de otro modelo."""
        cola = self._destinos[self.impresora.GetSelection()].nombre
        modelo = aviso_de_modelo(self._reimpresion.anotacion, cola, self._opciones.modelos_cola)
        self.aviso.avisar(" ".join(filter(None, (self._falta, modelo and traducir(modelo)))))
        self.aviso.Wrap(self.GetClientSize().width - self.FromDIP(16))
        self.Layout()

    def _elegir_canal(self) -> Canal | None:
        """La impresora elegida o el archivo que diga el usuario; None si cancela."""
        canal = self._destinos[self.impresora.GetSelection()].canal
        if canal is not None:
            return canal
        with wx.FileDialog(
            self, _("Guardar el trabajo"), defaultFile=f"{self._nombre}.prn", wildcard=TIPOS_PRN,
            style=wx.FD_SAVE,
        ) as dialogo:
            return CanalArchivo(dialogo.GetPath()) if dialogo.ShowModal() == wx.ID_OK else None

    def _enviar(self) -> None:
        if self._enviando:
            return
        canal = self._elegir_canal()
        if canal is None:
            return
        canales = canales_de_trabajos(canal, len(self._reimpresion.trabajos))
        if not confirmar_sustituir(self, canales):
            return
        self._enviando = True
        self.enviar.SetLabel(_("Enviando…"))
        threading.Thread(target=self._entregar, args=(canal, canales), daemon=True).start()

    def _entregar(self, canal: Canal, canales: list[Canal]) -> None:
        """Envía los trabajos y, si todos llegan, los anota otra vez."""
        anotacion, trabajos = self._reimpresion.anotacion, self._reimpresion.trabajos
        error = entregar(canales, trabajos, self._nombre)
        aviso = None
        if error is None:
            aviso = registrar(
                trabajos, self._reimpresion.procedencia, anotacion.modelo, canal, anotacion.copias)
        wx.CallAfter(self._al_terminar, error, aviso)

    def _al_terminar(self, error: str | None, aviso: str | None) -> None:
        self._enviando = False
        self.enviar.SetLabel(_("Reim&primir"))
        if error is not None:
            wx.MessageBox(error, _("No se pudo enviar"), wx.OK | wx.ICON_ERROR, self)
            return
        if aviso is not None:
            mostrar_error(self, _("Registro de impresiones"), aviso)
        self.EndModal(wx.ID_OK)

    def _cancelar(self) -> None:
        if self._enviando:
            wx.Bell()
        else:
            self.EndModal(wx.ID_CANCEL)
