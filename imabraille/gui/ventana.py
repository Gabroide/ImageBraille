"""Ventana principal: menús, barra de estado y paneles de opciones, líneas y vista."""

from dataclasses import replace

import win32con
import win32gui
import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.apariencia import GestorApariencia
from imabraille.gui.archivo import Archivo
from imabraille.gui.dialogo_apariencia import elegir_apariencia
from imabraille.gui.dialogos_archivo import confirmar_perder_edicion
from imabraille.gui.documento import TrabajoDocumento
from imabraille.gui.editor import Editor
from imabraille.gui.hojas import cambiar_papel, division_de, repartir_imagen
from imabraille.gui.menus import menus_principales, poner_menus
from imabraille.gui.panel_importados import PanelImportados
from imabraille.gui.panel_lineas import PanelLineas, consejo_sin_lineas, texto_totales
from imabraille.gui.panel_opciones import PanelOpciones
from imabraille.gui.panel_regiones import PanelRegiones
from imabraille.gui.panel_rotulos import PanelRotulos
from imabraille.gui.revision_imagen import RevisorImagen
from imabraille.gui.salida import Salida
from imabraille.gui.tarea import Tarea
from imabraille.gui.teclas import cambiar_panel
from imabraille.gui.ventana_dibujo import VentanaDibujo
from imabraille.gui.ventana_texto import VentanaTexto
from imabraille.gui.vista import Vista
from imabraille.i18n import _, traducir
from imabraille.nucleo.apariencia import Apariencia
from imabraille.nucleo.configuracion import cargar_configuracion, ruta_configuracion
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.filtros import OpcionesFiltro, Preajuste
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.pagina import Pagina, PaginaNoValida
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso, Resultado


class Ventana(wx.Frame):
    def __init__(self, aplicacion: wx.App) -> None:
        # El modo oscuro de Windows solo se puede activar antes de crear la ventana.
        self.apariencia = GestorApariencia(self._al_cambiar_apariencia)
        self.apariencia.activar_oscuro(
            aplicacion, cargar_configuracion(ruta_configuracion()).apariencia.tema)
        super().__init__(None, title="ImaBraille", size=(1400, 800))
        self.proceso: Proceso | None = None
        self.resultado: Resultado | None = None
        self.al_dia = False  # si `resultado` corresponde a las opciones actuales
        self.archivo = Archivo(self)
        self.salida = Salida(self)
        self._texto: VentanaTexto | None = None
        self.pagina = Pagina.desde_formato("A4")
        self.formulas = Escritura.PALABRAS  # cómo se ven las fórmulas en las gráficas
        self.tarea = Tarea(
            self._calcular, self._al_empezar, self._al_terminar, self._al_fallar, wx.CallAfter)
        self.CreateStatusBar(2)
        self.SetStatusWidths([-3, -2])
        self._casillas = poner_menus(self, menus_principales(self))

        # Se desplaza si con letra grande los paneles no caben.
        fondo = self._fondo = desplazable.ScrolledPanel(self)
        self.opciones = PanelOpciones(fondo, self._al_cambiar_opciones)
        self.lineas = PanelLineas(fondo, self.recalcular, self.resaltar_linea)
        self.rotulos = PanelRotulos(fondo, self)
        self.regiones = PanelRegiones(fondo, self)
        self.importados = PanelImportados(fondo, self)
        self.importados.Hide()
        self.vista = Vista(fondo)
        self.vista.SetMinSize((300, 200))
        self.editor = Editor(self.vista, lambda: (self.proceso, self.resultado), self._al_editar, self.estado)
        self.revision = RevisorImagen(fondo, self.editor, self)
        disposicion = wx.BoxSizer(wx.HORIZONTAL)
        disposicion.Add(self.opciones, 0, wx.EXPAND | wx.ALL, 4)
        for paneles in ((self.lineas, self.rotulos), (self.regiones, self.importados)):
            columna = wx.BoxSizer(wx.VERTICAL)
            for panel in paneles:
                columna.Add(panel, 1, wx.EXPAND)
            disposicion.Add(columna, 0, wx.EXPAND | wx.ALL, 4)
        columna = wx.BoxSizer(wx.VERTICAL)
        columna.Add(self.vista, 1, wx.EXPAND)
        columna.Add(self.revision.panel, 0, wx.EXPAND)
        disposicion.Add(columna, 1, wx.EXPAND | wx.ALL, 4)
        fondo.SetSizer(disposicion)
        fondo.SetupScrolling()
        principal = wx.BoxSizer(wx.VERTICAL)
        principal.Add(fondo, 1, wx.EXPAND)
        self.SetSizer(principal)
        self.documento = TrabajoDocumento(self)
        principal.Add(self.documento.panel, 1, wx.EXPAND)
        self.Bind(wx.EVT_CHAR_HOOK, self._al_pulsar)
        self.Bind(wx.EVT_CLOSE, self._al_cerrar)
        self.Bind(wx.EVT_SYS_COLOUR_CHANGED, lambda e: (e.Skip(), self.apariencia.refrescar()))
        self.apariencia.preparar(self)
        self.estado(_("Abra una imagen con Control+O."))
        self.archivo.cargar_configuracion()

    def estado(self, texto: str, campo: int = 0) -> None:
        self.SetStatusText(texto, campo)

    def avisar(self, texto: str) -> None:
        """Mensaje breve en la barra de estado y por el lector de pantalla."""
        if self.documento.visible:
            self.estado(texto)
            self.documento.panel.avisar(texto)
        else:
            self.editor.voz.anunciar(texto)

    def _al_pulsar(self, evento: wx.KeyEvent) -> None:
        """Escape vuelve al documento, salvo si debe quitar la selección o cerrar una lista."""
        control = wx.Window.FindFocus()
        ocupado = (control is self.vista and self.vista.seleccion is not None) or (
            isinstance(control, wx.Choice)
            and win32gui.SendMessage(control.GetHandle(), win32con.CB_GETDROPPEDSTATE, 0, 0))
        if evento.GetKeyCode() == wx.WXK_ESCAPE and self.documento.editando is not None and not ocupado:
            self.documento.volver()
        else:
            evento.Skip()

    def ver_documento(self, visible: bool) -> None:
        """Cambia entre el panel de documento y los de imagen."""
        self._fondo.Show(not visible)
        self.documento.panel.Show(visible)
        self.Layout()

    # Imagen y opciones nuevas.
    def mostrar_proceso(
        self, proceso: Proceso, manuales: dict[str, bool], capas_ocultas: frozenset[str] = frozenset()
    ) -> None:
        """Empieza a trabajar con otra imagen y sus líneas elegidas a mano."""
        self.importados.capas_ocultas = capas_ocultas
        self.lineas.vaciar()
        self.lineas.manuales.update(manuales)
        self.poner_proceso(proceso)
        self._casillas["imagen"].Check(self.vista.ver_imagen)
        self._casillas["puntos"].Check(self.vista.ver_puntos)
        self.recalcular()

    def poner_opciones(self, pagina: Pagina, preproceso: OpcionesPreproceso, filtro: OpcionesFiltro) -> None:
        """Pone las opciones en los controles. Lanza `ValueError`, sin cambiar nada, si no caben."""
        self.opciones.comprobar(pagina, preproceso)
        self.poner_pagina(pagina)
        self.opciones.aplicar_preajuste(Preajuste("", preproceso, filtro))

    def poner_pagina(self, pagina: Pagina) -> None:
        """Cambia el papel sin calcular nada."""
        self.opciones.papel.poner(pagina)
        self.pagina = pagina

    def quitar_proceso(self) -> None:
        """Deja de trabajar con la imagen actual."""
        self.tarea.cancelar()
        self.proceso = self.resultado = None
        self.al_dia = False
        self.vista.vaciar()
        self.lineas.vaciar()
        self._empezar_paneles()

    def _empezar_paneles(self) -> None:
        for panel in (self.rotulos, self.regiones, self.importados, self.revision):
            panel.empezar()

    def poner_proceso(self, proceso: Proceso) -> None:
        """Cambia el proceso sin tocar las opciones ni las líneas elegidas, y sin calcular."""
        self.proceso, self.resultado = proceso, None
        self.vista.poner_imagen(proceso.imagen, proceso.encaje)
        self._empezar_paneles()

    def cambiar_tamano(self, real: bool) -> bool:
        """Dibujo importado a tamaño real o ajustado a la página. False si el usuario no quiere."""
        if not confirmar_perder_edicion(self, self.proceso.edicion):
            return False
        self.poner_proceso(self.proceso.con_pagina(self.pagina, real))
        self.recalcular()
        return True

    def repartir(self) -> None:
        repartir_imagen(self)

    # Opciones y cálculo.
    def _al_cambiar_opciones(self, cambia_pagina: bool) -> None:
        if cambia_pagina:
            try:
                pagina = self.opciones.pagina()
            except PaginaNoValida as error:
                self.estado(_("Papel no válido: {error}").format(error=traducir(error)))
                return
            if pagina == self.pagina:
                return
            if self.proceso is not None and not confirmar_perder_edicion(self, self.proceso.edicion):
                self.opciones.papel.poner(self.pagina)
                return
            self.pagina = pagina
            if self.proceso is not None:
                cambiar_papel(self, pagina)
        self.recalcular()

    def recalcular(self) -> None:
        """Pide un cálculo nuevo con las opciones actuales (se agrupan los seguidos)."""
        if self.proceso is None:
            return
        self.al_dia = False
        self.tarea.cancelar()
        try:
            preproceso, filtro = self.opciones.preproceso(), self.importados.con_capas(self.opciones.filtro())
        except ValueError as error:
            self.estado(_("Opciones no válidas: {error}").format(error=traducir(error)))
            return
        self.tarea.pedir(self.proceso, preproceso, filtro, dict(self.lineas.manuales))

    @staticmethod
    def _calcular(
        proceso: Proceso, preproceso: OpcionesPreproceso, filtro: OpcionesFiltro, manuales: dict[str, bool]
    ) -> tuple:
        return proceso, preproceso, filtro, proceso.ejecutar(preproceso, filtro, manuales)

    def _al_empezar(self) -> None:
        buscando = self.proceso is not None and self.proceso.rotulos_pendientes
        self.estado(_("Buscando rótulos y detectando líneas…") if buscando else _("Detectando líneas…"))

    def _al_terminar(self, datos: tuple) -> None:
        proceso, preproceso, filtro, resultado = datos
        if proceso is not self.proceso:
            return
        # La edición pudo cambiar mientras se calculaba: se vuelve a aplicar aquí.
        resultado = replace(resultado, malla=proceso.edicion.aplicar(resultado.conversion.malla))
        self.lineas.mostrar(resultado.detectadas, filtro, proceso.encaje.mm_por_px)
        self._al_editar(resultado)
        self.al_dia = True
        self.editor.al_cambiar_resultado()
        self.rotulos.mostrar()
        self.regiones.mostrar(resultado.texturas)
        self.importados.mostrar(resultado.detectadas, filtro)
        consejo = consejo_sin_lineas(preproceso, filtro, len(resultado.detectadas), len(resultado.conservadas))
        self.estado(consejo or _("Detección terminada."))
        if consejo:
            wx.Bell()

    def _al_fallar(self, error: Exception) -> None:
        anotar("Error al detectar líneas", error)
        self.rotulos.mostrar()
        self.estado(_("No se pudieron detectar las líneas. Pruebe otro modo de detección o una imagen más pequeña."))
        wx.Bell()

    def resaltar_linea(self, identificador: str | None) -> None:
        detectadas = () if self.resultado is None else self.resultado.detectadas
        self.vista.resaltar(next((x for x in detectadas if x.identificador == identificador), None))

    # Edición y ver.
    def _al_editar(self, resultado: Resultado) -> None:
        """Muestra un resultado nuevo (calculado o editado a mano) y su resumen."""
        self.resultado = resultado
        division = division_de(self.proceso, resultado)
        self.vista.poner_resultado(resultado.malla, resultado.conversion, self.proceso.encaje, division)
        self.revision.pedir(resultado)
        self.estado(texto_totales(resultado), 1)

    def cambiar_capas(self, _evento: wx.CommandEvent) -> None:
        self.vista.ver_imagen = self._casillas["imagen"].IsChecked()
        self.vista.ver_puntos = self._casillas["puntos"].IsChecked()
        self.vista.Refresh()

    # Apariencia.
    def elegir_apariencia(self, padre: wx.Window) -> None:
        """Abre el diálogo de apariencia sobre la ventana dada y recuerda lo elegido."""
        if elegir_apariencia(padre, self.apariencia):
            self.archivo.guardar_configuracion()

    def _al_cambiar_apariencia(self, apariencia: Apariencia) -> None:
        self.editor.breves = apariencia.anuncios_breves

    def abrir_texto(self) -> None:
        """Abre la ventana de tratamiento de textos o vuelve a la que ya está abierta."""
        if not self._texto:  # una ventana ya destruida por wx vale False
            self._texto = VentanaTexto(self)
            self._texto.Show()
        self._texto.Iconize(False)
        self._texto.Raise()

    def cambiar_panel(self, sentido: int) -> None:
        paneles = (
            self.documento.panel.zonas if self.documento.visible
            else [p for p in (
                self.opciones, self.lineas, self.rotulos, self.regiones, self.importados, self.vista,
                self.revision.panel) if p.IsShown()])
        self.estado(cambiar_panel(paneles, sentido).GetName())

    def _al_cerrar(self, evento: wx.CloseEvent) -> None:
        if evento.CanVeto() and not (
            all(v.confirmar_cambios() for v in self.GetChildren() if isinstance(v, (VentanaTexto, VentanaDibujo)))
            and self.archivo.confirmar_cambios()
        ):
            evento.Veto()
            return
        self.archivo.guardar_configuracion()
        for tarea in (self.tarea, self.documento.tarea, self.revision):
            tarea.cancelar()
        evento.Skip()
