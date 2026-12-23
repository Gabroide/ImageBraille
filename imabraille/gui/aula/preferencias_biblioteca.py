"""Preferencias de la biblioteca (carpeta y autor) y apertura de la carpeta elegida."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.controles import agregar, boton, botones_aceptar
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.entrada import MAXIMOS, ErrorBiblioteca
from imabraille.nucleo.biblioteca.filas import describir_acceso
from imabraille.nucleo.biblioteca.propuesta import autor_de
from imabraille.nucleo.configuracion import OpcionesBiblioteca

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def pedir_almacen(padre: wx.Window, principal: "Ventana") -> Almacen | None:
    """La biblioteca elegida. Si no hay ninguna o no se puede leer, deja elegir otra."""
    carpeta = principal.archivo.biblioteca.carpeta
    if not carpeta:
        return elegir_biblioteca(padre, principal)
    try:
        with wx.BusyCursor():
            return Almacen(Path(carpeta))
    except ErrorBiblioteca as error:
        pregunta = _("{error} ¿Elegir otra carpeta?").format(error=traducir(error))
    if wx.MessageBox(
        pregunta, _("Biblioteca"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_ERROR, padre) != wx.YES:
        return None
    return elegir_biblioteca(padre, principal)


def elegir_biblioteca(padre: wx.Window, principal: "Ventana") -> Almacen | None:
    """Muestra las preferencias, las recuerda y devuelve la biblioteca. None si se cancela."""
    with DialogoPreferencias(padre, principal) as dialogo:
        if dialogo.ShowModal() != wx.ID_OK:
            return None
        principal.archivo.biblioteca = dialogo.opciones
        almacen = dialogo.almacen
    principal.archivo.guardar_configuracion()
    return almacen


class DialogoPreferencias(wx.Dialog):
    """Al aceptar, `opciones` son las elegidas y `almacen`, la carpeta, que ya se ha probado."""

    def __init__(self, padre: wx.Window, principal: "Ventana") -> None:
        super().__init__(
            padre, title=_("Preferencias de la biblioteca"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.opciones: OpcionesBiblioteca = principal.archivo.biblioteca
        self.almacen: Almacen | None = None
        caja = wx.BoxSizer(wx.VERTICAL)
        self.carpeta = agregar(
            self, caja, _("&Carpeta de la biblioteca, en este equipo o en la red del centro:"),
            wx.TextCtrl, value=self.opciones.carpeta, size=(560, -1))
        botones = wx.BoxSizer(wx.HORIZONTAL)
        boton(self, botones, _("E&xaminar…"), self._examinar)
        boton(self, botones, _("&Probar el acceso"), self._probar)
        caja.Add(botones, 0, wx.EXPAND)
        self.aviso = Aviso(self)
        self.aviso.SetMinSize(self.FromDIP(wx.Size(560, 60)))
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        self.autor = agregar(
            self, caja, _("&Su nombre, que verán los demás docentes:"), wx.TextCtrl,
            value=autor_de(self.opciones.autor))
        self.autor.SetMaxLength(MAXIMOS["autor"])
        botones_aceptar(self, caja, self._aceptar)
        self.SetSizerAndFit(caja)
        principal.apariencia.preparar(self)
        self.CentreOnParent()
        self.carpeta.SetFocus()

    def _examinar(self) -> None:
        with wx.DirDialog(
            self, _("Carpeta de la biblioteca"), self.carpeta.GetValue()) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            self.carpeta.ChangeValue(dialogo.GetPath())
        self._probar()

    def _abrir(self) -> Almacen:
        """La carpeta escrita. Lanza `ErrorBiblioteca`."""
        carpeta = Path(self.carpeta.GetValue().strip().strip('"'))
        if not carpeta.is_absolute():
            raise ErrorBiblioteca(
                _("Escriba la ruta completa de la carpeta o elíjala con Examinar."))
        with wx.BusyCursor():
            return Almacen(carpeta)

    def _probar(self) -> None:
        try:
            texto = describir_acceso(self._abrir())
        except ErrorBiblioteca as error:
            texto = error
        self.aviso.avisar("")
        self.aviso.avisar(traducir(texto))
        self.aviso.Wrap(self.GetClientSize().width - self.FromDIP(16))
        self.Layout()

    def _aceptar(self) -> None:
        try:
            self.almacen = self._abrir()
        except ErrorBiblioteca as error:
            mostrar_error(self, _("No se puede usar la carpeta"), error)
            self.carpeta.SetFocus()
            return
        if self.almacen.solo_lectura:
            wx.MessageBox(
                traducir(describir_acceso(self.almacen)), _("Biblioteca de solo lectura"),
                wx.OK | wx.ICON_WARNING, self)
        self.opciones = OpcionesBiblioteca(
            str(self.almacen.carpeta), " ".join(self.autor.GetValue().split()))
        self.EndModal(wx.ID_OK)
