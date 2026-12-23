"""Diálogo con los datos de un ejercicio: enunciado, material o pauta, respuesta y variantes."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.aula.controles import agregar, boton, botones_aceptar
from imabraille.gui.aula.dialogo_variantes import DialogoVariantes
from imabraille.gui.aula.panel_busqueda import PanelBusqueda
from imabraille.gui.aula.panel_pauta import PanelPauta
from imabraille.gui.aula.preferencias_biblioteca import pedir_almacen
from imabraille.gui.dialogos_archivo import TIPOS_PROYECTO, elegir_ruta, mostrar_error
from imabraille.gui.estadistica.asistente_estadistica import AsistenteEstadistica
from imabraille.gui.geometria.asistente_figura import AsistenteFigura
from imabraille.gui.graficas.asistente import Asistente
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz
from imabraille.nucleo.fichas.filas import describir_material, fila_dato
from imabraille.nucleo.fichas.material import leer_material
from imabraille.nucleo.fichas.modelo import (
    MAX_LINEAS_RESPUESTA, Ejercicio, ErrorFicha, Material, MaterialArchivo, MaterialIncrustado,
)
from imabraille.nucleo.fichas.pautas import TipoPauta
from imabraille.nucleo.fichas.variantes import EstadoVariable, Variantes, azar_de, generar
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import (
    EXTENSION, EstadoDibujo, Proyecto, ProyectoDocumento, escribir_proyecto, leer_proyecto,
)

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_NADA, _MATERIAL = 0, 1  # lugares de la primera lista; después van las pautas


class DialogoEjercicio(wx.Dialog):
    """Al aceptar, `ejercicio` es el escrito. `pagina` y `semilla` son las de la ficha.

    Un ejercicio nuevo puede empezar con el `material` ya elegido.
    """

    def __init__(
        self, padre: wx.Window, principal: "Ventana", ejercicio: Ejercicio | None, pagina: Pagina,
        semilla: int, material: Material | None = None,
    ) -> None:
        super().__init__(
            padre, title=_("Añadir ejercicio") if ejercicio is None else _("Editar ejercicio"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal, self._pagina, self._semilla = principal, pagina, semilla
        self.ejercicio = ejercicio
        self._material: Material | None = ejercicio.material if ejercicio else material
        self._proyecto: Proyecto | ProyectoDocumento | EstadoDibujo | None = None
        self._variantes: Variantes | None = ejercicio.variantes if ejercicio else None
        self.busqueda: PanelBusqueda | None = None  # en su pestaña, al abrirla
        cuerpo = self._cuerpo = desplazable.ScrolledPanel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.enunciado = agregar(
            cuerpo, caja, _("En&unciado:"), wx.TextCtrl, style=wx.TE_MULTILINE, size=(560, 80),
            value=ejercicio.enunciado if ejercicio else "")
        self.con = agregar(
            cuerpo, caja, _("Se &trabaja con:"), wx.Choice, choices=[
                _("solo el enunciado"), _("un material: gráfica, figura, imagen o documento"),
                *(_("pauta: {pauta}").format(pauta=_(t.value)) for t in TipoPauta)])
        self._crear_material(cuerpo, caja)
        self.pauta = PanelPauta(cuerpo, ejercicio.pauta if ejercicio else None)
        caja.Add(self.pauta, 0, wx.EXPAND)
        self.lineas = agregar(
            cuerpo, caja, _("&Líneas en blanco para la respuesta:"), wx.SpinCtrl, min=0,
            max=MAX_LINEAS_RESPUESTA, initial=ejercicio.lineas_respuesta if ejercicio else 0)
        self.solucion = agregar(
            cuerpo, caja, _("&Solución escrita, solo para el solucionario:"), wx.TextCtrl,
            style=wx.TE_MULTILINE, size=(560, 60), value=ejercicio.solucion if ejercicio else "")
        cuerpo.SetSizer(caja)
        cuerpo.SetupScrolling()
        self.aviso = Aviso(self)
        exterior = wx.BoxSizer(wx.VERTICAL)
        exterior.Add(cuerpo, 1, wx.EXPAND | wx.ALL, 4)
        exterior.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones_aceptar(self, exterior, self._aceptar)
        self.SetSizer(exterior)
        elegido = _NADA
        if ejercicio is not None and ejercicio.pauta is not None:
            elegido = 2 + list(TipoPauta).index(ejercicio.pauta.tipo)
        elif self._material is not None:
            elegido = _MATERIAL
            self._leer(self._material)
        self.con.SetSelection(elegido)
        self.con.Bind(wx.EVT_CHOICE, lambda _e: self._activar())
        principal.apariencia.preparar(self)
        self._activar()
        self.CentreOnParent()
        self.enunciado.SetFocus()

    def _crear_material(self, padre: wx.Window, caja: wx.Sizer) -> None:
        """Panel con el proyecto elegido, las formas de elegirlo y sus variantes."""
        self.panel_material = wx.Panel(padre)
        interior = wx.BoxSizer(wx.VERTICAL)
        self.material = agregar(
            self.panel_material, interior, _("&Material:"), wx.TextCtrl, style=wx.TE_READONLY)
        self.fuentes = wx.Notebook(self.panel_material)
        propias = wx.Panel(self.fuentes)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for texto, accion in (
            (_("Elegir &archivo…"), self._elegir_archivo),
            (_("Crear &gráfica…"), lambda: self._crear(Asistente, _("gráfica"))),
            (_("Crear &figura…"), lambda: self._crear(AsistenteFigura, _("figura"))),
            (_("Crear gráfico &estadístico…"),
             lambda: self._crear(AsistenteEstadistica, _("gráfico estadístico"))),
        ):
            boton(propias, botones, texto, accion)
        propias.SetSizer(botones)
        self.fuentes.AddPage(propias, _("Archivo o asistente"))
        self.pagina_biblioteca = wx.Panel(self.fuentes)
        self.pagina_biblioteca.SetSizer(wx.BoxSizer(wx.VERTICAL))
        self.fuentes.AddPage(self.pagina_biblioteca, _("Biblioteca"))
        self.fuentes.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._al_cambiar_fuente)
        interior.Add(self.fuentes, 0, wx.EXPAND | wx.ALL, 4)
        self.variantes = agregar(
            self.panel_material, interior, _("Datos que cambian en cada alumno:"), wx.TextCtrl,
            style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 50))
        self.cambiar_variantes = boton(
            self.panel_material, interior, _("&Variantes…"), self._pedir_variantes)
        self.panel_material.SetSizer(interior)
        caja.Add(self.panel_material, 0, wx.EXPAND)

    @property
    def _pauta_elegida(self) -> TipoPauta | None:
        lugar = self.con.GetSelection() - 2
        return list(TipoPauta)[lugar] if lugar >= 0 else None

    def _activar(self) -> None:
        """Deja a la vista solo lo que se usa."""
        self.panel_material.Show(self.con.GetSelection() == _MATERIAL)
        self.pauta.mostrar(self._pauta_elegida)
        self.material.ChangeValue(
            describir_material(self._proyecto, self._principal.formulas, interfaz())
            if self._proyecto is not None else _("ninguno"))
        self._escribir_variantes()
        self._cuerpo.Layout()
        self._principal.apariencia.ajustar_tamano(self)

    def _escribir_variantes(self) -> None:
        self.cambiar_variantes.Enable(isinstance(self._proyecto, EstadoVariable))
        datos = self._variantes.datos if self._variantes else ()
        self.variantes.ChangeValue(
            "\n".join(fila_dato(d).en(interfaz()) for d in datos) or _("ninguno"))

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.Layout()

    # Material.
    def _leer(self, material: Material) -> bool:
        """Lee el proyecto. False, tras avisar, si no se puede."""
        try:
            with wx.BusyCursor():
                self._proyecto = leer_proyecto(leer_material(material), material.nombre)
        except ValueError as error:
            mostrar_error(self, _("No se puede usar el material"), error)
            return False
        return True

    def _poner_material(self, material: Material) -> None:
        if not self._leer(material):
            return
        perdidas, self._material, self._variantes = self._variantes, material, None
        self._activar()
        aviso = _("Material: {material}.").format(material=self.material.GetValue())
        if perdidas is not None:
            aviso += " " + _("Se han quitado las variantes, que eran del material anterior.")
        self._avisar(aviso)
        self.material.SetFocus()

    def _elegir_archivo(self) -> None:
        ruta = elegir_ruta(self, _("Elegir material"), TIPOS_PROYECTO)
        if ruta is not None:
            self._poner_material(MaterialArchivo(ruta))

    def _al_cambiar_fuente(self, evento: wx.BookCtrlEvent) -> None:
        """La biblioteca se abre la primera vez que se va a su pestaña."""
        evento.Skip()
        if evento.GetSelection() == 1 and self.busqueda is None:
            wx.CallAfter(self._abrir_biblioteca)

    def _abrir_biblioteca(self) -> None:
        almacen = pedir_almacen(self, self._principal)
        if almacen is None:
            self.fuentes.SetSelection(0)
            return
        self._almacen, pagina = almacen, self.pagina_biblioteca
        self.busqueda = PanelBusqueda(
            pagina, almacen, self._elegir_de_biblioteca, solo_proyectos=True)
        caja = pagina.GetSizer()
        caja.Add(self.busqueda, 1, wx.EXPAND)
        boton(pagina, caja, _("P&oner como material"), self._elegir_de_biblioteca)
        self.fuentes.InvalidateBestSize()
        self._principal.apariencia.refrescar()  # para los controles nuevos
        self._cuerpo.Layout()
        self.busqueda.texto.SetFocus()

    def _elegir_de_biblioteca(self) -> None:
        entrada = self.busqueda.elegida
        if entrada is None:
            self.busqueda.avisar(_("No hay ningún trabajo elegido."))
            return
        try:
            material = self._almacen.material(entrada)
        except ValueError as error:
            mostrar_error(self, _("No se puede usar el material"), error)
            return
        self._poner_material(material)

    def _crear(self, clase: Callable[..., wx.Dialog], nombre: str) -> None:
        """Hace un proyecto con un asistente. Se guarda dentro de la ficha."""
        with clase(self._principal, padre=self) as asistente:
            if asistente.ShowModal() != wx.ID_OK:
                return
            contenido = escribir_proyecto(asistente.estado)
        self._poner_material(MaterialIncrustado(f"{nombre}{EXTENSION}", contenido))

    def _pedir_variantes(self) -> None:
        with DialogoVariantes(
            self, self._principal, self._proyecto, self._variantes, self._semilla
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            self._variantes = dialogo.variantes
        self._escribir_variantes()

    # Aceptar.
    def leer(self) -> Ejercicio:
        """El ejercicio escrito. Lanza `ErrorFicha`."""
        tipo, con_material = self._pauta_elegida, self.con.GetSelection() == _MATERIAL
        if con_material and self._material is None:
            raise ErrorFicha(_("Elija el material o cree uno."))
        ejercicio = Ejercicio(
            self.enunciado.GetValue(), self._material if con_material else None,
            self.lineas.GetValue(), self.solucion.GetValue(),
            None if tipo is None else self.pauta.pauta(tipo),
            self._variantes if con_material else None)
        if ejercicio.pauta is not None and tipo is TipoPauta.EJES:
            ejercicio.pauta.ventana.construir(self._pagina)
        if ejercicio.variantes is not None:
            generar(ejercicio.variantes, self._proyecto, azar_de(self._semilla, None))
        return ejercicio

    def _aceptar(self) -> None:
        try:
            with wx.BusyCursor():
                self.ejercicio = self.leer()
        except ValueError as error:
            mostrar_error(self, _("El ejercicio no está completo"), error)
            if not self.enunciado.GetValue().strip():
                self.enunciado.SetFocus()
            return
        self.EndModal(wx.ID_OK)
