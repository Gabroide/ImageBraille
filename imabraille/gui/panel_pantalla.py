"""Pantalla táctil: qué parte del dibujo se ve en ella, conexión y exportación."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np
import wx

from imabraille.gui.aula.controles import agregar, boton
from imabraille.gui.conexion_pantalla import ConexionPantalla
from imabraille.gui.dialogo_exportar_pantalla import DialogoExportarPantalla
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.fuente_pantalla import FuentePantalla
from imabraille.gui.menus import menu_accesibilidad, poner_menus
from imabraille.gui.tarea import Tarea
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz, traducir
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.funciones.ventana import ErrorVentana
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pantallas.controladores.catalogo import CONTROLADORES
from imabraille.nucleo.pantallas.controladores.modelo import Boton, ErrorPantalla
from imabraille.nucleo.pantallas.generacion import VistaPantalla
from imabraille.nucleo.pantallas.origenes import Origen
from imabraille.nucleo.pantallas.perfiles import PERFILES
from imabraille.nucleo.pantallas.sesion import Sesion, describir, dibujar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana
    from imabraille.gui.ventana_dibujo import VentanaDibujo

_PX_POR_PIN = 6
_SIN_PUNTOS = _("No hay puntos que mostrar.")
_LIMITE = _("No hay más dibujo en esa dirección.")


class PanelPantalla(wx.Frame):
    """Una sola para todo el programa: enseña el dibujo de la última ventana que la abrió."""

    def __init__(self, principal: "Ventana") -> None:
        super().__init__(principal, title=_("Pantalla táctil - ImaBraille"), size=(700, 800))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal = principal
        self._fuente: FuentePantalla | None = None
        self._malla: MallaPuntos | None = None  # la de la vista de la fuente
        self._origen: Origen | None = None
        self._claves = sorted(PERFILES, key=lambda clave: clave not in CONTROLADORES)
        self.sesion = Sesion(PERFILES[self._claves[0]])
        self._tarea = Tarea(
            dibujar, lambda: None, self._mostrar, self._al_fallar, wx.CallAfter, espera=0.15)
        self._crear_menus()
        self.CreateStatusBar()
        panel = wx.Panel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.aparato = agregar(
            panel, caja, _("&Modelo:"), wx.Choice, choices=[PERFILES[c].nombre for c in self._claves])
        self.aparato.SetSelection(0)
        self.conexion = ConexionPantalla(
            panel, caja, self._avisar, self._al_conectar, self._al_pulsar)
        self.exportar = boton(panel, caja, _("E&xportar…"), self._exportar)
        self.pines = wx.StaticBitmap(panel, name=_("Vista previa de los pines"))
        caja.Add(self.pines, 0, wx.ALL, 4)
        self.avisos = agregar(
            panel, caja, _("A&visos:"), wx.TextCtrl, 1, size=(400, 80),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.aviso = Aviso(panel)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 4)
        panel.SetSizer(caja)
        self._panel = panel
        principal.apariencia.preparar(self)
        self.conexion.poner_aparato(self._claves[0])
        self.aparato.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar_aparato())
        # También si se cierra el programa. El aviso del marco llega tarde.
        self.aviso.Bind(wx.EVT_WINDOW_DESTROY, self._al_destruir)
        self.aparato.SetFocus()

    def _crear_menus(self) -> None:
        gestor = self._principal.apariencia
        # Aquí Control+más y Control+menos son del zoom de la pantalla, no de la letra.
        accesibilidad = [
            elemento and (elemento[0], elemento[1].partition("\t")[0], elemento[2])
            for elemento in menu_accesibilidad(
                lambda: self._principal.elegir_apariencia(self),
                lambda: elegir_idioma(self, self._principal),
                lambda pasos: self._avisar(gestor.cambiar_letra(pasos)))]
        poner_menus(self, {
            _("&Pantalla"): [
                (wx.ID_ANY, _("&Acercar\tCtrl++"), lambda _e: self._al_pulsar(Boton.ACERCAR)),
                (wx.ID_ANY, _("A&lejar\tCtrl+-"), lambda _e: self._al_pulsar(Boton.ALEJAR)),
                None,
                (wx.ID_ANY, _("A la &derecha\tAlt+Right"),
                 lambda _e: self._al_pulsar(Boton.DERECHA)),
                (wx.ID_ANY, _("A la &izquierda\tAlt+Left"),
                 lambda _e: self._al_pulsar(Boton.IZQUIERDA)),
                (wx.ID_ANY, _("A&rriba\tAlt+Up"), lambda _e: self._al_pulsar(Boton.ARRIBA)),
                (wx.ID_ANY, _("A&bajo\tAlt+Down"), lambda _e: self._al_pulsar(Boton.ABAJO)),
                (wx.ID_ANY, _("&Centrar en el cursor\tCtrl+Shift+C"), lambda _e: self._centrar()),
                (wx.ID_ANY, _("&Qué se ve\tCtrl+I"), lambda _e: self._anunciar()),
                None,
                (wx.ID_ANY, _("E&xportar…\tCtrl+Shift+X"), lambda _e: self._exportar()),
                (wx.ID_CLOSE, _("C&errar la ventana\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("A&ccesibilidad"): accesibilidad,
        })

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self.aviso.avisar(texto)
        self.aviso.Wrap(self._panel.GetClientSize().width - 8)
        self._panel.Layout()

    # De qué ventana es el dibujo.
    def poner_fuente(self, ventana: "Ventana | VentanaDibujo") -> None:
        """Enseña el dibujo de esa ventana desde ahora."""
        if self._fuente is not None and self._fuente.ventana is ventana:
            return
        self._soltar()
        self._fuente = FuentePantalla(ventana)
        self._fuente.vista.al_cambiar.append(self._actualizar)
        self._fuente.vista.Bind(wx.EVT_WINDOW_DESTROY, self._al_perder_fuente)
        self._actualizar()
        # Después de que el lector de pantalla lea la ventana.
        wx.CallAfter(self._anunciar)

    def _soltar(self) -> None:
        if self._fuente is not None and self._fuente.vista:
            self._fuente.vista.al_cambiar.remove(self._actualizar)
            self._fuente.vista.Unbind(wx.EVT_WINDOW_DESTROY, handler=self._al_perder_fuente)
        self._fuente = self._malla = self._origen = None
        self.sesion.poner_origen(None)
        self.sesion.marcar(None)

    def _al_perder_fuente(self, evento: wx.WindowDestroyEvent) -> None:
        evento.Skip()
        self._soltar()
        if self:  # al cerrar el programa se destruyen las dos ventanas
            self._dibujar()

    def _actualizar(self) -> None:
        """Dibuja otra vez si han cambiado los puntos o el lugar del recorrido."""
        malla, recorrido = self._fuente.vista.malla, self._fuente.recorrido()
        if malla is self._malla and recorrido == self.sesion.marca:
            return
        if malla is not self._malla:
            self._malla, origen = malla, self._fuente.origen()
            if origen is not self._origen:
                self._origen = origen
                self.sesion.poner_origen(origen, conservar=True)
        self.sesion.marcar(recorrido)
        self._dibujar()

    # Dibujo.
    def _dibujar(self) -> None:
        if self.sesion.pantalla is None:
            self._tarea.cancelar()
            self.pines.SetBitmap(wx.NullBitmap)
            self.avisos.ChangeValue(_SIN_PUNTOS)
            self.SetStatusText(_SIN_PUNTOS)
            return
        self.SetStatusText(self._descripcion())
        self._tarea.pedir(*self.sesion.copia())

    def _mostrar(self, dibujado: tuple[VistaPantalla, MallaPuntos]) -> None:
        vista, malla = dibujado
        grises = np.kron(np.where(malla.matriz, 0, 255), np.ones((_PX_POR_PIN,) * 2))
        rgb = np.repeat(grises.astype(np.uint8)[..., None], 3, axis=2)
        self.pines.SetBitmap(wx.Bitmap.FromBuffer(rgb.shape[1], rgb.shape[0], rgb.tobytes()))
        avisos = [traducir(aviso) for aviso in vista.avisos]
        if self._fuente.oculta_edicion:
            avisos.append(_("Los puntos editados a mano no se ven en las gráficas de funciones."))
        self.avisos.ChangeValue("\n".join(avisos))
        self._panel.Layout()
        self._enviar(malla)

    def _enviar(self, malla: MallaPuntos) -> None:
        self.sesion.controlador = self.conexion.controlador
        try:
            self.sesion.enviar(malla)
        except ErrorPantalla as error:
            self._avisar(traducir(error))

    def _al_fallar(self, error: Exception) -> None:
        self.avisos.ChangeValue(self._explicar(error))
        self._avisar(self._explicar(error))

    def _explicar(self, error: Exception) -> str:
        if isinstance(error, ErrorVentana):
            return " ".join((traducir(error), _("Pruebe a acercar con Control+más.")))
        if isinstance(error, ErrorTraduccion):
            return traducir(error)
        anotar("Error al dibujar en la pantalla táctil", error)
        return _("No se ha podido dibujar esta parte. Pruebe con otro zoom.")

    def _cambiar_aparato(self) -> None:
        clave = self._claves[self.aparato.GetSelection()]
        self.conexion.poner_aparato(clave)
        self.sesion.poner_perfil(PERFILES[clave])
        self._dibujar()
        if clave not in CONTROLADORES:
            self._avisar(_(
                "El {modelo} todavía no tiene conexión directa: exporte el dibujo y cárguelo en el "
                "aparato.").format(modelo=PERFILES[clave].nombre))

    def _al_conectar(self) -> None:
        self.sesion.olvidar_envio()
        self._dibujar()

    # Zoom y desplazamiento, desde el teclado o desde el aparato.
    def _al_pulsar(self, orden: Boton) -> None:
        sesion = self.sesion
        acciones: dict[Boton, tuple[Callable[[], bool], str]] = {
            Boton.ACERCAR: (sesion.acercar, _("No se puede acercar más.")),
            Boton.ALEJAR: (sesion.alejar, _("Ya se ve el dibujo entero.")),
            Boton.IZQUIERDA: (lambda: sesion.desplazar(-1, 0), _LIMITE),
            Boton.DERECHA: (lambda: sesion.desplazar(1, 0), _LIMITE),
            Boton.ARRIBA: (lambda: sesion.desplazar(0, -1), _LIMITE),
            Boton.ABAJO: (lambda: sesion.desplazar(0, 1), _LIMITE),
        }
        accion, limite = acciones[orden]
        if sesion.pantalla is None:
            self._avisar(_SIN_PUNTOS)
        elif accion():
            self._dibujar()
            self._anunciar()
        else:
            self._avisar(limite)

    def _centrar(self) -> None:
        lugar = None if self._fuente is None else self._fuente.cursor()
        if self.sesion.pantalla is None or lugar is None:
            self._avisar(_SIN_PUNTOS)
        elif self.sesion.pantalla.zoom == 1:
            self._avisar(_("Ya se ve el dibujo entero. Acérquelo antes con Control+más."))
        else:
            self.sesion.centrar(lugar)
            self._dibujar()
            self._anunciar()

    def _descripcion(self) -> str:
        return describir(self.sesion, interfaz(), self._principal.formulas)

    def _anunciar(self) -> None:
        if self:  # se llama también con retraso
            self._avisar(_SIN_PUNTOS if self.sesion.pantalla is None else self._descripcion())

    # Exportar y cerrar.
    def _exportar(self) -> None:
        pantalla = self.sesion.pantalla
        if pantalla is None or not self._fuente.al_dia:
            self._avisar(_SIN_PUNTOS if pantalla is None else _(
                "El cálculo no ha terminado. Espere o revise las opciones."))
            return
        try:
            with wx.BusyCursor():
                malla = pantalla.generar().malla
        except (ErrorTraduccion, ValueError) as error:
            mostrar_error(self, _("No se pudo exportar"), ValueError(self._explicar(error)))
            return
        with DialogoExportarPantalla(
            self, self._fuente, malla, self.sesion.perfil.formatos, pantalla.zoom == 1,
            self._principal.archivo.biblioteca.autor,
        ) as dialogo:
            self._principal.apariencia.preparar(dialogo)
            if dialogo.ShowModal() == wx.ID_OK:
                self._avisar(_("Exportado a {archivo}.").format(archivo=dialogo.ruta.name))

    def _al_destruir(self, evento: wx.WindowDestroyEvent) -> None:
        evento.Skip()
        self._tarea.cancelar()
        self._soltar()
        self.conexion.cerrar()


def abrir_pantalla(ventana: "Ventana | VentanaDibujo", principal: "Ventana") -> None:
    """Enseña el dibujo de `ventana` en el panel, que se abre si no lo estaba."""
    if ventana.editor.vista.malla is None:
        principal.avisar(_SIN_PUNTOS + " " + _(
            "Abra una imagen o, en un documento, pulse Entrar sobre una de las suyas."))
        return
    panel = next((v for v in principal.GetChildren() if isinstance(v, PanelPantalla)), None)
    if panel is None:
        panel = PanelPantalla(principal)
        panel.Show()
    panel.poner_fuente(ventana)
    panel.Iconize(False)
    panel.Raise()
