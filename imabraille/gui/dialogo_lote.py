"""Diálogo «Convertir por lotes»: archivos, opciones, progreso, resumen e impresión."""

import os
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.errores import texto_inesperado
from imabraille.gui.papel import ControlesPapel
from imabraille.gui.tarea import Tarea
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz, ngettext, traducir
from imabraille.impresion.exportadores import FORMATOS_LOTE
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.informe_lote import Avance, InformeLote
from imabraille.nucleo.lotes import ADMITIDAS, ErrorLote, Lote, OpcionesLote, buscar_archivos, ejecutar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

CARPETA_SALIDA = "braille"  # la que se propone, dentro de la de los archivos
_TIPOS = _("Imágenes y documentos ({patron})|{patron}").format(
    patron=";".join(f"*{e}" for e in ADMITIDAS))


def convertir_lote(principal: "Ventana") -> None:
    """Abre el diálogo con el papel de la ventana principal."""
    with DialogoLote(principal) as dialogo:
        dialogo.ShowModal()


class DialogoLote(wx.Dialog):
    """No se puede cerrar mientras convierte: Cancelar para el lote y después se cierra."""

    def __init__(self, principal: "Ventana") -> None:
        super().__init__(
            principal, title=_("Convertir por lotes"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal = principal
        self._archivos: tuple[Path, ...] = ()
        self._carpeta: Path | None = None  # None si se eligieron archivos sueltos
        self._lote: Lote | None = None
        self._informe: InformeLote | None = None
        self._cancelar: threading.Event | None = None  # solo mientras convierte
        self._tarea = Tarea(
            self._ejecutar, lambda: None, self._al_terminar, self._al_fallar, wx.CallAfter, espera=0)

        cuerpo = self._cuerpo = desplazable.ScrolledPanel(self)
        entrada, opciones = wx.BoxSizer(wx.VERTICAL), wx.BoxSizer(wx.VERTICAL)
        self._crear_entrada(cuerpo, entrada)
        self._crear_opciones(cuerpo, opciones)
        self._crear_progreso(cuerpo, opciones)
        columnas = wx.BoxSizer(wx.HORIZONTAL)
        columnas.Add(entrada, 1, wx.EXPAND | wx.ALL, 8)
        columnas.Add(opciones, 1, wx.EXPAND | wx.ALL, 8)
        cuerpo.SetSizer(columnas)
        self.aviso = Aviso(self)
        botones = wx.BoxSizer(wx.HORIZONTAL)
        self.empezar = wx.Button(self, label=_("Empe&zar"))
        self.cerrar = wx.Button(self, wx.ID_CANCEL, _("Ca&ncelar"))
        botones.Add(self.empezar, 0, wx.ALL, 8)
        botones.Add(self.cerrar, 0, wx.ALL, 8)
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(cuerpo, 1, wx.EXPAND)
        disposicion.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        disposicion.Add(botones, 0, wx.ALIGN_RIGHT)
        self.SetSizer(disposicion)
        self.empezar.SetDefault()
        self.empezar.Bind(wx.EVT_BUTTON, lambda _e: self._empezar())
        self.Bind(wx.EVT_BUTTON, self._al_cancelar, id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, self._al_cancelar)
        self._activar()
        cuerpo.SetupScrolling()
        principal.apariencia.preparar(self)
        principal.apariencia.ajustar_tamano(self)
        self.CentreOnParent()
        self.elegir_carpeta.SetFocus()

    # Construcción: cada etiqueta se crea justo antes de su control para que NVDA la lea.
    @staticmethod
    def _poner(
        padre: wx.Window, caja: wx.Sizer, texto: str, clase: type[wx.Window], **opciones: object
    ) -> wx.Window:
        caja.Add(wx.StaticText(padre, label=texto), 0, wx.TOP, 4)
        control = clase(padre, **opciones)
        caja.Add(control, 0, wx.EXPAND)
        return control

    @staticmethod
    def _boton(
        padre: wx.Window, caja: wx.Sizer, texto: str, accion: Callable[[], None]
    ) -> wx.Button:
        boton = wx.Button(padre, label=texto)
        boton.Bind(wx.EVT_BUTTON, lambda _e: accion())
        caja.Add(boton, 0, wx.TOP, 4)
        return boton

    def _crear_entrada(self, padre: wx.Window, caja: wx.Sizer) -> None:
        self.elegir_carpeta = self._boton(
            padre, caja, _("Elegir &carpeta…"), self._elegir_carpeta)
        self.subcarpetas = wx.CheckBox(padre, label=_("&Incluir subcarpetas"))
        self.subcarpetas.Bind(wx.EVT_CHECKBOX, lambda _e: self._buscar())
        caja.Add(self.subcarpetas, 0, wx.TOP, 4)
        self.elegir_archivos = self._boton(
            padre, caja, _("Elegir &archivos…"), self._elegir_archivos)
        self.lista = self._poner(
            padre, caja, _("Arc&hivos que se convertirán:"), wx.ListBox, size=(340, 200))
        self.salida = self._poner(padre, caja, _("Carpeta de &salida:"), wx.TextCtrl)
        self.examinar = self._boton(padre, caja, _("E&xaminar…"), self._elegir_salida)

    def _crear_opciones(self, padre: wx.Window, caja: wx.Sizer) -> None:
        self.papel = ControlesPapel(padre, caja, lambda: None)
        self.papel.poner(self._principal.pagina)
        self.preajuste = self._poner(
            padre, caja, _("Preaj&uste:"), wx.Choice, choices=[_(n) for n in PREAJUSTES])
        self.tabla = self._poner(
            padre, caja, _("Ta&bla braille de los documentos:"), wx.Choice,
            choices=[_(tabla.nombre) for tabla in Tabla])
        self.formato = self._poner(
            padre, caja, _("F&ormato de salida:"), wx.Choice,
            choices=[f"{_(f.nombre)} ({f.extension})" for f in FORMATOS_LOTE])
        for control in (self.preajuste, self.formato):
            control.SetSelection(0)
        self.tabla.SetSelection(list(Tabla).index(self._principal.archivo.idiomas.tabla))

    def _crear_progreso(self, padre: wx.Window, caja: wx.Sizer) -> None:
        self.progreso = self._poner(padre, caja, _("Progreso:"), wx.Gauge)
        self.resumen = self._poner(
            padre, caja, _("Resu&ltado:"), wx.TextCtrl, size=(340, 90),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.abrir_salida = self._boton(
            padre, caja, _("Abrir carpeta &de salida"), lambda: self._abrir(self._lote.salida))
        self.ver_informe = self._boton(
            padre, caja, _("&Ver informe"), lambda: self._abrir(self._informe.ruta))
        self.imprimir = self._boton(padre, caja, _("Imprimi&r todo…"), self._imprimir)

    def _activar(self) -> None:
        """Deja activo solo lo que se puede usar ahora."""
        libre, informe = self._cancelar is None, self._informe
        for control in (
            self.elegir_carpeta, self.subcarpetas, self.elegir_archivos, self.salida, self.examinar,
            self.preajuste, self.tabla, self.formato, self.empezar,
        ):
            control.Enable(libre)
        self.papel.activar(libre)
        self.abrir_salida.Enable(libre and informe is not None)
        self.ver_informe.Enable(libre and informe is not None and informe.ruta is not None)
        self.imprimir.Enable(libre and informe is not None and bool(informe.paginas))

    # Archivos y carpeta de salida.
    def _elegir_carpeta(self) -> None:
        with wx.DirDialog(
            self, _("Carpeta con las imágenes y los documentos"),
            style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST,
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            self._carpeta = Path(dialogo.GetPath())
        self._buscar()

    def _buscar(self) -> None:
        """Busca en la carpeta elegida. Con archivos sueltos, la casilla no cambia nada."""
        if self._carpeta is None:
            return
        try:
            with wx.BusyCursor():
                archivos = buscar_archivos(self._carpeta, self.subcarpetas.GetValue())
        except ErrorLote as error:
            mostrar_error(self, _("No se puede leer la carpeta"), error)
            return
        self.poner_archivos(archivos, self._carpeta)

    def _elegir_archivos(self) -> None:
        with wx.FileDialog(
            self, _("Imágenes y documentos"), wildcard=_TIPOS,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE,
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            archivos = tuple(map(Path, dialogo.GetPaths()))
        self._carpeta = None
        self.poner_archivos(archivos, archivos[0].parent)

    def poner_archivos(self, archivos: tuple[Path, ...], carpeta: Path) -> None:
        """Muestra los archivos y, si no hay carpeta de salida, propone una."""
        self._archivos = archivos
        self.lista.Set([
            str(ruta.relative_to(carpeta)) if ruta.is_relative_to(carpeta) else str(ruta)
            for ruta in archivos])
        if archivos and not self.salida.GetValue().strip():
            self.salida.SetValue(str(carpeta / CARPETA_SALIDA))
        n = len(archivos)
        self._avisar(ngettext(
            "{n} archivo para convertir.", "{n} archivos para convertir.", n).format(n=n))

    def _elegir_salida(self) -> None:
        with wx.DirDialog(self, _("Carpeta de salida"), self.salida.GetValue()) as dialogo:
            if dialogo.ShowModal() == wx.ID_OK:
                self.salida.SetValue(dialogo.GetPath())

    # Conversión.
    def _empezar(self) -> None:
        salida = Path(self.salida.GetValue().strip())
        try:
            if not self._archivos:
                raise ErrorLote(_("Elija antes una carpeta o archivos que convertir."))
            if not salida.is_absolute():
                raise ErrorLote(_("Escriba la ruta completa de la carpeta de salida o elíjala con Examinar."))
            opciones = OpcionesLote(
                self.papel.pagina(self._principal.salida.opciones.modelo), list(PREAJUSTES)[self.preajuste.GetSelection()],
                list(Tabla)[self.tabla.GetSelection()], FORMATOS_LOTE[self.formato.GetSelection()],
                self._principal.salida.opciones.impactos, self._principal.salida.tinta,
                self._principal.salida.perfil, self._principal.salida.microcapsulado)
        except ValueError as error:
            mostrar_error(self, _("No se puede empezar"), error)
            return
        self._lote, self._informe = Lote(self._archivos, opciones, salida), None
        self._cancelar = threading.Event()
        self.progreso.SetRange(len(self._archivos))
        self.progreso.SetValue(0)
        self.resumen.ChangeValue("")
        self.cerrar.SetLabel(_("Ca&ncelar"))
        self.cerrar.SetFocus()  # antes de desactivar el botón que tiene el foco
        self._activar()
        self._tarea.pedir(self._lote, self._cancelar)

    def _ejecutar(self, lote: Lote, cancelar: threading.Event) -> InformeLote:
        return ejecutar(
            lote, lambda avance: wx.CallAfter(self._al_avanzar, avance), cancelar.is_set,
            interfaz())

    def _al_avanzar(self, avance: Avance) -> None:
        if avance.resultado is None:
            self.SetTitle(_("{numero} de {total} - Convertir por lotes").format(
                numero=avance.numero, total=avance.total))
            return
        self.progreso.SetValue(avance.numero)
        self._avisar(avance.texto())

    def _al_terminar(self, informe: InformeLote) -> None:
        self._informe = informe
        self.resumen.ChangeValue(traducir(informe.resumen()))
        self._terminar(_("Lote cancelado.") if informe.cancelado else _("Lote terminado."))
        self.resumen.SetInsertionPoint(0)
        self.resumen.SetFocus()

    def _al_fallar(self, error: Exception) -> None:
        self._terminar(_("No se pudo convertir."))
        self.empezar.SetFocus()
        if not isinstance(error, ErrorLote):
            anotar("Error al convertir por lotes", error)
            error = RuntimeError(texto_inesperado())
        mostrar_error(self, _("No se pudo convertir"), error)

    def _terminar(self, texto: str) -> None:
        self._cancelar = None
        self.SetTitle(_("Convertir por lotes"))
        self.cerrar.SetLabel(_("Cerrar"))
        self._activar()
        self._avisar(texto)

    def _al_cancelar(self, _evento: wx.Event) -> None:
        if self._cancelar is None:
            self.EndModal(wx.ID_CANCEL)
        else:
            self._cancelar.set()
            self._avisar(_("Cancelando…"))

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar(texto)
        self.Layout()

    # Resultado.
    def _abrir(self, ruta: Path) -> None:
        """Abre la carpeta o el informe con el programa de Windows."""
        try:
            os.startfile(ruta)
        except OSError as error:
            mostrar_error(self, _("No se puede abrir"), error)

    def _imprimir(self) -> None:
        informe = self._informe
        if wx.MessageBox(
            traducir(informe.pregunta_imprimir()), _("Imprimir todo"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self,
        ) != wx.YES:
            return
        if self._principal.salida.imprimir_paginas(
            self, "lote", informe.documentos, self._lote.opciones.pagina, informe.avisos,
            informe.legibilidad, procedencias=informe.procedencias
        ):
            self._avisar(_("Lote enviado."))
