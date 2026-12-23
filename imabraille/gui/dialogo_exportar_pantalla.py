"""Diálogo que guarda en un archivo lo que se ve en la pantalla táctil."""

from pathlib import Path

import wx

from imabraille.gui.aula.controles import agregar, botones_aceptar
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.fuente_pantalla import FuentePantalla
from imabraille.i18n import _
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pantallas.exportar import (
    DatosEbraille, ErrorExportacion, a_ebraille, a_png,
)
from imabraille.nucleo.pantallas.perfiles import FormatoPantalla
from imabraille.nucleo.serializacion import escribir_seguro

_FORMATOS = {
    FormatoPantalla.PNG: (_("Imagen PNG"), ".png"),
    FormatoPantalla.EBRAILLE: (_("Libro eBraille, con los textos en braille"), ".ebrl"),
}
_PIXELES = (1, 10)  # por pin


class DialogoExportarPantalla(wx.Dialog):
    """Al aceptar, `ruta` es el archivo escrito. `completa`: si se ve todo el dibujo."""

    def __init__(
        self, padre: wx.Window, fuente: FuentePantalla, malla: MallaPuntos,
        formatos: tuple[FormatoPantalla, ...], completa: bool, autor: str,
    ) -> None:
        super().__init__(
            padre, title=_("Exportar para pantalla táctil"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ruta: Path | None = None
        self._fuente, self._malla, self._completa = fuente, malla, completa
        self._formatos = formatos
        caja = wx.BoxSizer(wx.VERTICAL)
        self.formato = agregar(
            self, caja, _("&Formato:"), wx.Choice, choices=[_FORMATOS[f][0] for f in formatos])
        self.formato.SetSelection(0)
        self.tamano = agregar(self, caja, _("&Tamaño de la imagen:"), wx.Choice, choices=[
            _("Un píxel por pin"), _("{n} píxeles por pin").format(n=_PIXELES[1])])
        self.tamano.SetSelection(0)
        self.datos = [
            agregar(self, caja, etiqueta, wx.TextCtrl, value=valor, size=(380, -1))
            for etiqueta, valor in (
                (_("Títul&o (eBraille):"), fuente.nombre), (_("A&utor (eBraille):"), autor),
                (_("&Productor de la edición en braille (eBraille):"), autor))]
        botones_aceptar(self, caja, self._aceptar)
        self.formato.Bind(wx.EVT_CHOICE, lambda _e: self._al_elegir())
        self._al_elegir()
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.formato.SetFocus()

    def _elegido(self) -> FormatoPantalla:
        return self._formatos[self.formato.GetSelection()]

    def _al_elegir(self) -> None:
        for campo in self.datos:
            campo.Enable(self._elegido() is FormatoPantalla.EBRAILLE)

    def _aceptar(self) -> None:
        nombre, extension = _FORMATOS[self._elegido()]
        try:
            contenido = self._contenido()
        except (ErrorExportacion, ErrorTraduccion) as error:
            mostrar_error(self, _("No se pudo exportar"), error)
            return
        ruta = elegir_ruta(
            self, self.GetTitle(), f"{nombre} (*{extension})|*{extension}",
            self._fuente.nombre + extension)
        if ruta is None:
            return
        try:
            escribir_seguro(ruta, contenido)
        except OSError as error:
            mostrar_error(self, _("No se pudo exportar"), error)
            return
        self.ruta = ruta
        self.EndModal(wx.ID_OK)

    def _contenido(self) -> bytes:
        pixeles = _PIXELES[self.tamano.GetSelection()]
        if self._elegido() is FormatoPantalla.PNG:
            return a_png(self._malla, pixeles)
        titulo, autor, productor = (campo.GetValue().strip() for campo in self.datos)
        datos = DatosEbraille(titulo, autor, productor, self._fuente.tabla, self._completa)
        return a_ebraille(datos, self._fuente.partes(self._malla), pixeles)
