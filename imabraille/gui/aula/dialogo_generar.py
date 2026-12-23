"""Diálogo que hace las copias de una ficha para nadie, un alumno o un grupo."""

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import wx

from imabraille.gui.aula.controles import agregar, boton
from imabraille.gui.aula.selector import pedir_destinatarios
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.errores import texto_inesperado
from imabraille.gui.tarea import Tarea
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.impresion.exportadores import FORMATOS_LOTE
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.aula.destinatario import nombrar
from imabraille.nucleo.braille.numeracion import ANCHO_MINIMO_NUMERADA
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.fichas.generacion import (
    OpcionesFichas, Preparacion, Versiones, copias_de, guardar, preparar,
)
from imabraille.nucleo.fichas.modelo import ErrorFicha, Ficha
from imabraille.nucleo.informe_lote import Avance, InformeLote

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class DialogoGenerar(wx.Dialog):
    """Primero se preparan las copias y se resume lo que ocupan; después se imprimen o se guardan.

    No se puede cerrar mientras trabaja: Cancelar lo para y después se cierra.
    """

    def __init__(self, padre: wx.Window, principal: "Ventana", ficha: Ficha, ruta: str) -> None:
        super().__init__(
            padre, title=_("Generar fichas"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal, self._ruta = principal, ruta  # la del archivo de la ficha
        opciones = principal.salida.opciones
        self._ficha = replace(ficha, pagina=replace(ficha.pagina, modelo=opciones.modelo))
        self._destinatarios = pedir_destinatarios(padre)
        self._preparacion: Preparacion | None = None
        self._imprimir_despues = False
        self._cancelar: threading.Event | None = None  # solo mientras trabaja
        self._tarea = Tarea(
            lambda trabajo: trabajo(), lambda: None, self._al_terminar, self._al_fallar,
            wx.CallAfter, espera=0)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.para = agregar(self, caja, _("&Para:"), wx.Choice, choices=[
            _("ninguno"), *(traducir(nombrar(d)) for d in self._destinatarios)])
        self.versiones = agregar(
            self, caja, _("&Versión:"), wx.Choice, choices=[_(v.value) for v in Versiones])
        self.doble = self._casilla(caja, _("&Doble cara (solo texto)"), opciones.doble_cara)
        self.numerar = self._casilla(caja, _("&Numerar páginas"), opciones.numerar)
        for lista in (self.para, self.versiones):
            lista.SetSelection(0)
            lista.Bind(wx.EVT_CHOICE, lambda _e: self._olvidar())
        self.preparar = boton(self, caja, _("Preparar y contar las &hojas"), self._preparar)
        self.progreso = agregar(self, caja, _("Progreso:"), wx.Gauge)
        self.resumen = agregar(
            self, caja, _("&Resumen:"), wx.TextCtrl, 1, size=(560, 110),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.formato = agregar(
            self, caja, _("&Formato de los archivos:"), wx.Choice,
            choices=[f"{_(f.nombre)} ({f.extension})" for f in FORMATOS_LOTE])
        self.formato.SetSelection(0)
        self.carpeta = agregar(self, caja, _("&Carpeta de salida:"), wx.TextCtrl)
        self.examinar = boton(self, caja, _("E&xaminar…"), self._elegir_carpeta)
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        self.imprimir = boton(self, botones, _("&Imprimir todo…"), self._imprimir)
        self.guardar = boton(
            self, botones, _("&Exportar a la carpeta"), lambda: self._guardar(False))
        self.ambas = boton(
            self, botones, _("Exportar e i&mprimir…"), lambda: self._guardar(True))
        self.cerrar = wx.Button(self, wx.ID_CANCEL, _("Cerrar"))
        botones.Add(self.cerrar, 0, wx.ALL, 4)
        caja.Add(botones, 0, wx.EXPAND)
        self.SetSizer(caja)
        self.Bind(wx.EVT_BUTTON, self._al_cancelar, id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, self._al_cancelar)
        principal.apariencia.preparar(self)
        self._activar()
        self.CentreOnParent()
        self.para.SetFocus()

    def _casilla(self, caja: wx.Sizer, texto: str, marcada: bool) -> wx.CheckBox:
        casilla = wx.CheckBox(self, label=texto)
        casilla.SetValue(marcada)
        casilla.Bind(wx.EVT_CHECKBOX, lambda _e: self._al_marcar())
        caja.Add(casilla, 0, wx.LEFT | wx.TOP, 8)
        return casilla

    def _activar(self) -> None:
        """Deja activo solo lo que se puede usar ahora."""
        libre = self._cancelar is None
        for control in (
            self.para, self.versiones, self.doble, self.preparar, self.formato, self.carpeta,
            self.examinar):
            control.Enable(libre)
        ancha = self._ficha.pagina.caracteres_por_linea >= ANCHO_MINIMO_NUMERADA
        self.numerar.Enable(libre and ancha)
        listo = libre and self._preparacion is not None and bool(
            self._preparacion.informe.documentos)
        for control in (self.imprimir, self.guardar, self.ambas):
            control.Enable(listo)

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.Layout()

    # Trabajo en segundo plano.
    def _trabajar(self, cuantos: int, trabajo: Callable[..., Any]) -> None:
        """Ejecuta `trabajo(avisar, cancelado)` en un hilo."""
        cancelar = self._cancelar = threading.Event()
        self.progreso.SetRange(cuantos)
        self.progreso.SetValue(0)
        self.cerrar.SetLabel(_("Cancelar"))
        self.cerrar.SetFocus()  # antes de desactivar el botón que tiene el foco
        self._activar()
        self._tarea.pedir(lambda: trabajo(
            lambda avance: wx.CallAfter(self._al_avanzar, avance), cancelar.is_set))

    def _al_avanzar(self, avance: Avance) -> None:
        if self and avance.resultado is not None:
            self.progreso.SetValue(avance.numero)
            self._avisar(avance.texto())

    def _al_terminar(self, resultado: Preparacion | InformeLote) -> None:
        self._parar()
        if isinstance(resultado, Preparacion):
            self._al_preparar(resultado)
        else:
            self._al_guardar(resultado)

    def _al_fallar(self, error: Exception) -> None:
        self._parar()
        self.preparar.SetFocus()
        if not isinstance(error, ErrorFicha):
            anotar("Error al generar las fichas", error)
            error = RuntimeError(texto_inesperado())
        mostrar_error(self, _("No se pudieron generar las fichas"), error)

    def _parar(self) -> None:
        self._cancelar = None
        self.cerrar.SetLabel(_("Cerrar"))
        self._activar()

    def _al_cancelar(self, _evento: wx.Event) -> None:
        if self._cancelar is None:
            self.EndModal(wx.ID_CANCEL)
        else:
            self._cancelar.set()
            self._avisar(_("Cancelando…"))

    # Preparar.
    def _olvidar(self) -> None:
        """Lo preparado era para otro destinatario u otra versión."""
        self._preparacion = None
        self.resumen.ChangeValue("")
        self._activar()

    def _preparar(self) -> None:
        elegido = self.para.GetSelection()
        try:
            copias = copias_de(
                self._ficha, list(Versiones)[self.versiones.GetSelection()],
                self._destinatarios[elegido - 1] if elegido else None,
                [d for d in self._destinatarios if isinstance(d, Alumno)])
        except ErrorFicha as error:
            mostrar_error(self, _("No se pueden generar las fichas"), error)
            return
        self._olvidar()
        ficha, perfil = self._ficha, self._principal.salida.perfil
        self._trabajar(len(copias), lambda avisar, cancelado: preparar(
            ficha, copias, avisar, cancelado, perfil))

    def _al_preparar(self, preparacion: Preparacion) -> None:
        if preparacion.informe.cancelado:
            self.preparar.SetFocus()
            self._avisar(_("Cancelado. No hay nada preparado."))
            return
        self._preparacion = preparacion
        self._activar()
        self._resumir()
        self.resumen.SetFocus()

    def _al_marcar(self) -> None:
        if self._preparacion is not None:
            self._resumir()

    def _resumir(self) -> None:
        """Cuenta las hojas con las casillas elegidas y lo anuncia."""
        numerar = self.numerar.GetValue() and self.numerar.IsEnabled()
        documentos = self._preparacion.documentos(numerar)
        texto = traducir(
            self._preparacion.resumen(repartir(documentos, self.doble.GetValue())))
        self.resumen.ChangeValue(texto)
        self.resumen.SetInsertionPoint(0)
        self._avisar(texto.partition("\n")[0])

    # Imprimir y guardar.
    def _recordar(self) -> None:
        """Las casillas pasan a las opciones de impresión de todo el programa."""
        salida = self._principal.salida
        salida.opciones = replace(
            salida.opciones, doble_cara=self.doble.GetValue(),
            numerar=self.numerar.GetValue() if self.numerar.IsEnabled()
            else salida.opciones.numerar)

    def _imprimir(self) -> None:
        """Lleva todas las copias al diálogo de imprimir, cada una en una hoja nueva."""
        self._recordar()
        informe = self._preparacion.informe
        if self._principal.salida.imprimir_paginas(
            self, self._ficha.cabecera.titulo, informe.documentos, self._ficha.pagina,
            informe.avisos, informe.legibilidad, con_destinatario=False,
            procedencias=self._preparacion.procedencias(self._ruta)
        ):
            self._avisar(_("Fichas enviadas."))

    def _elegir_carpeta(self) -> None:
        with wx.DirDialog(self, _("Carpeta de salida"), self.carpeta.GetValue()) as dialogo:
            if dialogo.ShowModal() == wx.ID_OK:
                self.carpeta.SetValue(dialogo.GetPath())

    def _guardar(self, imprimir: bool) -> None:
        """Guarda un archivo por copia y, si se pide, después abre el diálogo de imprimir."""
        carpeta = Path(self.carpeta.GetValue().strip())
        if not carpeta.is_absolute():
            mostrar_error(self, _("No se puede exportar"), ErrorFicha(_(
                "Escriba la ruta completa de la carpeta de salida o elíjala con Examinar.")))
            self.carpeta.SetFocus()
            return
        self._recordar()
        self._imprimir_despues = imprimir
        salida, preparacion = self._principal.salida, self._preparacion
        opciones = OpcionesFichas(
            FORMATOS_LOTE[self.formato.GetSelection()], salida.opciones.impactos,
            salida.opciones.doble_cara, self.numerar.GetValue() and self.numerar.IsEnabled(),
            salida.tinta, salida.microcapsulado, self._ruta)
        self._trabajar(
            len(preparacion.informe.documentos), lambda avisar, cancelado: guardar(
                preparacion, carpeta, opciones, avisar, cancelado))

    def _al_guardar(self, informe: InformeLote) -> None:
        avisos = [f"{r.origen.name}: {traducir(a)}" for r in informe.resultados for a in r.avisos]
        self.resumen.ChangeValue("\n".join((traducir(informe.resumen()), *avisos)))
        self.resumen.SetInsertionPoint(0)
        self.resumen.SetFocus()
        self._avisar(traducir(informe.resumen()).partition("\n")[0])
        if self._imprimir_despues and not informe.cancelado:
            self._imprimir()
