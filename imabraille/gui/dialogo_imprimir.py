"""Diálogo de imprimir: canal, impresora, copias, impactos, resumen y envío en un hilo."""

import threading
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import wx

from imabraille.gui.aula.selector import SelectorDestinatario
from imabraille.gui.caras import ID_REVISAR, ControlesCaras, boton_revisar
from imabraille.gui.envio import canales_de_trabajos, confirmar_sustituir, entregar
from imabraille.gui.modelo_impresora import ControlesModelo
from imabraille.gui.resumen_impresion import texto_resumen
from imabraille.i18n import _, traducir
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.canales import (
    Canal,
    CanalArchivo,
    CanalColaWindows,
    CanalTCP,
    ErrorEnvio,
    listar_colas,
)
from imabraille.impresion.index_v5 import generar_trabajos
from imabraille.nucleo.aula.destinatario import Destinatario
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.configuracion import OpcionesImpresion, TipoCanal
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.pagina import Pagina

TIPOS_PRN = _("Trabajo de impresora (*.prn)|*.prn")
_CANALES = {
    TipoCanal.COLA: _("cola de Windows"),
    TipoCanal.RED: _("red"),
    TipoCanal.ARCHIVO: _("archivo .prn"),
}


def crear_canal(opciones: OpcionesImpresion, archivo: str) -> tuple[Canal, str]:
    """Canal elegido y su descripción. Lanza `ErrorEnvio` si falta algún dato."""
    if opciones.canal is TipoCanal.COLA:
        if not opciones.cola:
            raise ErrorEnvio(_("Elija una impresora."))
        return CanalColaWindows(opciones.cola), _("la impresora «{impresora}»").format(
            impresora=opciones.cola)
    if opciones.canal is TipoCanal.RED:
        if not opciones.equipo:
            raise ErrorEnvio(_("Escriba el nombre o la dirección de la impresora en la red."))
        return CanalTCP(opciones.equipo, opciones.puerto), f"{opciones.equipo}:{opciones.puerto}"
    ruta = Path(archivo)
    if not ruta.name or not ruta.is_absolute():
        raise ErrorEnvio(_("Escriba la ruta completa del archivo o elíjala con Examinar."))
    if ruta.suffix.lower() != ".prn":
        ruta = ruta.with_name(f"{ruta.name}.prn")
    return CanalArchivo(ruta), _("el archivo «{archivo}»").format(archivo=ruta)


class DialogoImprimir(wx.Dialog):
    """Termina con `wx.ID_OK` si el trabajo se entregó; `opciones` guarda lo elegido.

    Con `ID_REVISAR` si, en su lugar, se quieren ver los hallazgos de la revisión.
    """

    def __init__(
        self,
        padre: wx.Window,
        nombre: str,
        documentos: Sequence[Sequence[PaginaBraille]],
        pagina: Pagina,
        avisos: list[str],
        opciones: OpcionesImpresion,
        legibilidad: Legibilidad | None,
        con_revisar: bool,
        destinatarios: Sequence[Destinatario] | None,
        procedencias: Sequence[Procedencia],
    ) -> None:
        super().__init__(padre, title=_("Imprimir {nombre}").format(nombre=nombre))
        self.opciones = opciones
        self._nombre, self._pagina, self._avisos = nombre, pagina, avisos
        self._procedencias = procedencias  # una por documento, para el registro de impresiones
        self._enviando = False
        colas: list[str] = []
        try:
            colas = listar_colas()
        except ErrorEnvio as error:
            self._avisos = [*avisos, str(error)]

        self._caja = wx.BoxSizer(wx.VERTICAL)
        # El resumen es un texto de solo lectura para poder recorrerlo con el lector.
        self.resumen = self._agregar(
            _("&Resumen:"), wx.TextCtrl, size=(460, 130),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        if legibilidad is not None and con_revisar:
            boton_revisar(self, self._caja, self._terminar)
        self.para = SelectorDestinatario(
            self, self._caja, destinatarios, documentos, pagina, legibilidad, self._al_elegir)
        self.caras = ControlesCaras(
            self, self._caja, documentos, pagina, opciones, self._resumir)
        self.modelo = ControlesModelo(
            self, self._caja, opciones, self.caras.doble.IsEnabled(), self._resumir)
        self.canal = self._agregar(_("&Enviar por:"), wx.Choice, choices=list(_CANALES.values()))
        self.canal.SetSelection(list(_CANALES).index(opciones.canal))
        self.cola = self._agregar(_("&Impresora:"), wx.Choice, choices=colas)
        if colas:
            self.cola.SetSelection(colas.index(opciones.cola) if opciones.cola in colas else 0)
            self.modelo.poner(opciones.modelo_de(self.cola.GetStringSelection()))
        self._resumir()
        self.equipo = self._agregar(
            _("&Nombre o dirección en la red:"), wx.TextCtrl, value=opciones.equipo)
        self.puerto = self._agregar(
            _("&Puerto:"), wx.SpinCtrl, min=1, max=65535, initial=opciones.puerto)
        self.archivo = self._agregar(_("&Archivo:"), wx.TextCtrl)
        self.examinar = wx.Button(self, label=_("E&xaminar…"))
        self._caja.Add(self.examinar, 0, wx.LEFT | wx.TOP, 8)
        self.copias = self._agregar(_("&Copias:"), wx.SpinCtrl, min=1, max=99, initial=1)
        self.impactos = self._agregar(
            _("I&mpactos por punto (1 a 3):"),
            wx.SpinCtrl, min=1, max=3, initial=opciones.impactos)
        botones = wx.StdDialogButtonSizer()
        self.enviar = wx.Button(self, wx.ID_OK, _("En&viar"))
        botones.AddButton(self.enviar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        self._caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(self._caja)
        self.enviar.SetDefault()
        self._activar_canal()
        self.resumen.SetFocus()

        self.canal.Bind(wx.EVT_CHOICE, lambda _e: self._activar_canal())
        self.cola.Bind(wx.EVT_CHOICE, lambda _e: self.modelo.elegir_cola(self.cola.GetStringSelection()))
        self.examinar.Bind(wx.EVT_BUTTON, self._examinar)
        self.Bind(wx.EVT_BUTTON, self._enviar, id=wx.ID_OK)
        self.Bind(wx.EVT_BUTTON, self._cancelar, id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, self._cancelar)

    def _agregar(self, texto: str, clase: type[wx.Window], **opciones: Any) -> Any:
        """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
        etiqueta = wx.StaticText(self, label=texto)
        control = clase(self, **opciones)
        self._caja.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self._caja.Add(control, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return control

    def _pagina_elegida(self) -> Pagina:
        """La página con el modelo elegido. Lanza `PaginaNoValida` si no admite el papel."""
        return replace(self._pagina, modelo=self.modelo.clave)

    def _al_elegir(self) -> None:
        self.caras.poner_documentos(self.para.documentos)
        self._resumir()

    def _resumir(self) -> None:
        try:
            texto = texto_resumen(
                self.caras.reparto, self._pagina_elegida(), self._avisos, self.modelo.encuadernacion,
                self.para.legibilidad)
        except ValueError as error:
            texto = traducir(error)
        self.resumen.ChangeValue(texto)
        self.resumen.SetInsertionPoint(0)
        self.Layout()

    def _tipo(self) -> TipoCanal:
        return list(_CANALES)[self.canal.GetSelection()]

    def _activar_canal(self) -> None:
        """Deja activos solo los controles del canal elegido."""
        tipo = self._tipo()
        self.cola.Enable(tipo is TipoCanal.COLA)
        self.equipo.Enable(tipo is TipoCanal.RED)
        self.puerto.Enable(tipo is TipoCanal.RED)
        self.archivo.Enable(tipo is TipoCanal.ARCHIVO)
        self.examinar.Enable(tipo is TipoCanal.ARCHIVO)

    def _examinar(self, _evento: wx.CommandEvent) -> None:
        with wx.FileDialog(
            self, _("Guardar el trabajo"), defaultFile=f"{self._nombre}.prn",
            wildcard=TIPOS_PRN, style=wx.FD_SAVE,
        ) as dialogo:
            if dialogo.ShowModal() == wx.ID_OK:
                self.archivo.SetValue(dialogo.GetPath())

    def _enviar(self, _evento: wx.CommandEvent) -> None:
        if self._enviando:
            return
        cola = self.cola.GetStringSelection() if self._tipo() is TipoCanal.COLA else None
        self.opciones = self.modelo.recordar(self.caras.recordar(replace(
            self.opciones, canal=self._tipo(), cola=self.cola.GetStringSelection(),
            equipo=self.equipo.GetValue().strip(), puerto=self.puerto.GetValue(),
            impactos=self.impactos.GetValue())), cola)
        copias = self.copias.GetValue()
        try:
            canal, destino = crear_canal(self.opciones, self.archivo.GetValue().strip())
            trabajos, *por_documento = (
                generar_trabajos(
                    reparto, self._pagina_elegida(), copias, self.opciones.impactos,
                    self.modelo.encuadernacion)
                for reparto in (self.caras.reparto, *self.caras.repartos))
        except (ErrorEnvio, ValueError) as error:
            self._mostrar_error(traducir(error))
            return
        canales = canales_de_trabajos(canal, len(trabajos))
        if len(trabajos) > 1 and isinstance(canal, CanalArchivo):
            destino = _("{total} archivos, de «{primero}» a «{ultimo}»").format(
                total=len(trabajos), primero=canales[0].ruta, ultimo=canales[-1].ruta.name)
        if not confirmar_sustituir(self, canales):
            return
        self._enviando = True
        # El foco sigue en el botón, así el lector lee su nombre nuevo.
        self.enviar.SetLabel(_("Enviando…"))
        # Una anotación por documento: al borrar a un alumno se borra solo su copia.
        entregas = list(zip(por_documento, self._procedencias_elegidas()))
        modelo = self.modelo.clave
        threading.Thread(target=self._entregar, daemon=True, args=(
            canales, destino, trabajos,
            lambda: [registrar(suyos, de, modelo, canal, copias) for suyos, de in entregas],
        )).start()

    def _procedencias_elegidas(self) -> list[Procedencia]:
        """Las de los documentos, con lo elegido en «Para:»."""
        elegido, legibilidad = self.para.elegido, self.para.legibilidad
        procedencias = list(self._procedencias)
        if elegido is not None:
            procedencias = [replace(p, destinatario=elegido) for p in procedencias]
        if legibilidad is not None and len(procedencias) == 1:
            procedencias = [replace(procedencias[0], legibilidad=legibilidad.puntuacion)]
        return procedencias

    def _entregar(
        self, canales: list[Canal], destino: str, trabajos: list[bytes],
        registrar_todo: Callable[[], list[str | None]],
    ) -> None:
        """Envía los trabajos y, si todos llegan, los anota."""
        error = entregar(canales, trabajos, self._nombre)
        avisos = registrar_todo() if error is None else []
        wx.CallAfter(self._al_terminar, destino, error, next(filter(None, avisos), ""))

    def _al_terminar(self, destino: str, error: str | None, aviso: str) -> None:
        self._enviando = False
        self.enviar.SetLabel(_("En&viar"))
        if error is not None:
            self._mostrar_error(error)
            return
        texto = _("Entregado. Destino: {destino}.").format(destino=destino)
        wx.MessageBox(
            f"{texto} {traducir(aviso)}".strip(), _("Envío terminado"),
            wx.OK | (wx.ICON_WARNING if aviso else wx.ICON_INFORMATION), self)
        self.EndModal(wx.ID_OK)

    def _mostrar_error(self, texto: str) -> None:
        wx.MessageBox(texto, _("No se pudo enviar"), wx.OK | wx.ICON_ERROR, self)

    def _cancelar(self, _evento: wx.Event) -> None:
        self._terminar(wx.ID_CANCEL)

    def _terminar(self, codigo: int) -> None:
        """No se cierra a mitad de un envío: el resultado debe poder anunciarse."""
        if self._enviando:
            wx.Bell()
        else:
            self.EndModal(codigo)
