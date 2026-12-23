"""Guardar en la biblioteca el trabajo de cualquier ventana, con sus datos ya propuestos."""

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Protocol

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.aula.controles import agregar, botones_aceptar
from imabraille.gui.aula.preferencias_biblioteca import pedir_almacen
from imabraille.gui.aula.selector import pedir_destinatarios
from imabraille.gui.aula.ventana_biblioteca import VentanaBiblioteca
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.errores import texto_inesperado
from imabraille.gui.tarea import Tarea
from imabraille.gui.voz import Aviso
from imabraille.i18n import IDIOMAS, _, traducir
from imabraille.nucleo.aula.alumnado import Grupo
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.contenido import paginas_de
from imabraille.nucleo.biblioteca.entrada import MAXIMOS, DatosEntrada, Entrada, ErrorBiblioteca
from imabraille.nucleo.biblioteca.propuesta import (
    Trabajo, autor_de, proponer, separar_etiquetas, tabla_de,
)
from imabraille.nucleo.braille.tablas import tabla_de_idioma
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.legibilidad.perfiles import NOMBRES, PERFILES
from imabraille.nucleo.legibilidad.resumen import Legibilidad, resumir

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class Origen(Protocol):
    """Quien tiene el trabajo: la ventana o, en la principal, su `Archivo`."""

    def trabajo(self) -> Trabajo | None:
        """Lo que se va a guardar, o None tras avisar de que no hay nada."""

    def poner_entrada(self, entrada: Entrada) -> None:
        """Recuerda de qué entrada es el trabajo."""


def guardar_en_biblioteca(
    padre: wx.Window, principal: "Ventana", origen: Origen | None = None
) -> None:
    """Pide los datos y guarda el trabajo. `origen` es la misma ventana si no se indica."""
    origen = origen or padre
    try:
        trabajo = origen.trabajo()
    except ValueError as error:
        mostrar_error(padre, _("No se puede guardar en la biblioteca"), error)
        return
    almacen = None if trabajo is None else pedir_almacen(padre, principal)
    if almacen is None:
        return
    try:
        almacen.exigir_escritura()
    except ErrorBiblioteca as error:
        mostrar_error(padre, _("No se puede guardar en la biblioteca"), error)
        return
    with DialogoGuardarBiblioteca(padre, principal, almacen, trabajo) as dialogo:
        if dialogo.ShowModal() != wx.ID_OK:
            return
        entrada = dialogo.entrada
    origen.poner_entrada(entrada)
    for ventana in principal.GetChildren():
        if isinstance(ventana, VentanaBiblioteca):
            ventana.panel.actualizar(anunciar=False)
    padre.avisar(_("Guardado en la biblioteca: «{titulo}», versión {n}.").format(
        titulo=entrada.datos.titulo, n=entrada.version))


class DialogoGuardarBiblioteca(wx.Dialog):
    """Al terminar con `wx.ID_OK`, `entrada` es la que se ha guardado."""

    def __init__(
        self, padre: wx.Window, principal: "Ventana", almacen: Almacen, trabajo: Trabajo
    ) -> None:
        super().__init__(
            padre, title=_("Guardar en la biblioteca"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.entrada: Entrada | None = None
        self._almacen, self._trabajo = almacen, trabajo
        tabla = tabla_de(
            trabajo.contenido, tabla_de_idioma(principal.rotulos.opciones().idioma))
        self._datos = proponer(
            trabajo, tabla, principal.salida.perfil, autor_de(principal.archivo.biblioteca.autor))
        self._paginas: Sequence[PaginaBraille] | None = None
        self._guardando = self._aparte = False
        self._tarea = Tarea(
            self._calcular, lambda: None, self._al_terminar, self._al_fallar, wx.CallAfter,
            espera=0)
        cuerpo = desplazable.ScrolledPanel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self._crear_controles(cuerpo, caja)
        cuerpo.SetSizer(caja)
        cuerpo.SetupScrolling()
        self.aviso = Aviso(self)
        exterior = wx.BoxSizer(wx.VERTICAL)
        exterior.Add(cuerpo, 1, wx.EXPAND | wx.ALL, 4)
        exterior.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones_aceptar(self, exterior, self._aceptar)
        self.SetSizer(exterior)
        self.Bind(wx.EVT_BUTTON, lambda _e: self._cancelar(), id=wx.ID_CANCEL)
        self.Bind(wx.EVT_CLOSE, lambda _e: self._cancelar())
        principal.apariencia.preparar(self)
        principal.apariencia.ajustar_tamano(self)
        self.CentreOnParent()
        self.titulo.SetFocus()
        self._medir()

    def _crear_controles(self, padre: wx.Window, caja: wx.Sizer) -> None:
        datos, anterior = self._datos, self._trabajo.entrada
        self.como = None
        if anterior is not None:
            self.como = agregar(padre, caja, _("&Guardar como:"), wx.Choice, choices=[
                _("versión nueva de «{titulo}»").format(titulo=anterior.datos.titulo),
                _("trabajo nuevo, aparte del anterior")])
            self.como.SetSelection(0)
        self.titulo = self._texto(padre, caja, _("Tít&ulo:"), "titulo")
        self.descripcion = self._texto(
            padre, caja, _("&Descripción:"), "descripcion", style=wx.TE_MULTILINE, size=(520, 60))
        self._grupos = [
            d for d in pedir_destinatarios(self.GetParent()) if isinstance(d, Grupo)]
        if self._grupos:
            self.grupo = agregar(
                padre, caja, _("Tomar la asignatura &y el curso del grupo:"), wx.Choice,
                choices=[_("ninguno"), *(traducir(g.texto()) for g in self._grupos)])
            self.grupo.SetSelection(0)
            self.grupo.Bind(wx.EVT_CHOICE, lambda _e: self._poner_grupo())
        self.asignatura = self._texto(padre, caja, _("A&signatura:"), "asignatura")
        self.curso = self._texto(padre, caja, _("Cu&rso:"), "curso")
        self.tema = self._texto(padre, caja, _("&Tema:"), "tema")
        self.etiquetas = agregar(
            padre, caja, _("&Etiquetas, separadas por comas:"), wx.TextCtrl,
            value=", ".join(datos.etiquetas))
        self.autor = self._texto(padre, caja, _("&Autor:"), "autor")
        self.idioma = agregar(
            padre, caja, _("&Idioma:"), wx.Choice, choices=[_(n) for n in IDIOMAS.values()])
        self.idioma.SetSelection(list(IDIOMAS).index(datos.idioma))
        self.perfil = agregar(
            padre, caja, _("&Perfil de lector recomendado:"), wx.Choice,
            choices=[_(n) for n in NOMBRES.values()])
        self.perfil.SetSelection(list(NOMBRES).index(datos.perfil))
        self.perfil.Bind(wx.EVT_CHOICE, lambda _e: self._medir())
        self.calculado = agregar(
            padre, caja, _("Tabla &braille y legibilidad:"), wx.TextCtrl, style=wx.TE_READONLY)

    def _texto(
        self, padre: wx.Window, caja: wx.Sizer, etiqueta: str, campo: str, **opciones: object
    ) -> wx.TextCtrl:
        control = agregar(
            padre, caja, etiqueta, wx.TextCtrl, value=getattr(self._datos, campo), **opciones)
        control.SetMaxLength(MAXIMOS[campo])
        return control

    def _poner_grupo(self) -> None:
        lugar = self.grupo.GetSelection() - 1
        if lugar >= 0:
            self.asignatura.ChangeValue(self._grupos[lugar].asignatura)
            self.curso.ChangeValue(self._grupos[lugar].curso)
            self.aviso.avisar(_("Puestos la asignatura y el curso del grupo."))
            self.Layout()

    # Legibilidad.
    @property
    def _perfil(self) -> str:
        return list(NOMBRES)[self.perfil.GetSelection()]

    def _medir(self) -> None:
        """Calcula la legibilidad para el perfil elegido."""
        self._escribir_calculado(_("calculando la legibilidad…"))
        self._tarea.pedir(self._perfil, None)

    def _escribir_calculado(self, legibilidad: str) -> None:
        self.calculado.ChangeValue(f"{_(self._datos.tabla.nombre)}. {legibilidad}")

    def _calcular(
        self, perfil: str, datos: DatosEntrada | None
    ) -> tuple[Legibilidad | None, Entrada | None]:
        """En el hilo: mide y, si hay `datos`, guarda."""
        if self._paginas is None:
            self._paginas = paginas_de(self._trabajo.contenido, self._datos.tabla)
        legibilidad = resumir(self._paginas, PERFILES[perfil])
        if datos is None:
            return legibilidad, None
        datos = replace(datos, legibilidad=None if legibilidad is None else legibilidad.puntuacion)
        anterior = self._trabajo.entrada
        if anterior is None or self._aparte:
            return legibilidad, self._almacen.crear(datos, self._trabajo.contenido)
        return legibilidad, self._almacen.versionar(anterior, datos, self._trabajo.contenido)

    def _al_terminar(self, hecho: tuple[Legibilidad | None, Entrada | None]) -> None:
        if not self:
            return
        legibilidad, self.entrada = hecho
        self._escribir_calculado(
            _("Sin gráficos que revisar.") if legibilidad is None
            else f"{traducir(legibilidad.texto())}.")
        if self.entrada is not None:
            self.EndModal(wx.ID_OK)

    def _al_fallar(self, error: Exception) -> None:
        if not self:
            return
        self._guardando = False
        if not isinstance(error, ValueError):
            anotar("Error al preparar un trabajo para la biblioteca", error)
            error = RuntimeError(texto_inesperado())
        if self._paginas is None:
            self._escribir_calculado(_("No se ha podido calcular la legibilidad."))
        self.aviso.avisar("")
        mostrar_error(self, _("No se puede guardar en la biblioteca"), error)

    # Aceptar.
    def leer(self) -> DatosEntrada:
        """Los datos escritos. Lanza `ErrorBiblioteca`."""
        return replace(
            self._datos, titulo=self.titulo.GetValue(), descripcion=self.descripcion.GetValue(),
            asignatura=self.asignatura.GetValue(), curso=self.curso.GetValue(),
            tema=self.tema.GetValue(), etiquetas=separar_etiquetas(self.etiquetas.GetValue()),
            autor=self.autor.GetValue(), idioma=list(IDIOMAS)[self.idioma.GetSelection()],
            perfil=self._perfil)

    def _aceptar(self) -> None:
        if self._guardando:
            return
        try:
            datos = self.leer()
        except ErrorBiblioteca as error:
            mostrar_error(self, _("Los datos no están completos"), error)
            (self.etiquetas if self.titulo.GetValue().strip() else self.titulo).SetFocus()
            return
        self._guardando = True
        self._aparte = self.como is not None and self.como.GetSelection() == 1
        self.aviso.avisar(_("Guardando en la biblioteca…"))
        self.Layout()
        self._tarea.pedir(self._perfil, datos)

    def _cancelar(self) -> None:
        """No se cierra mientras guarda: el resultado debe poder anunciarse."""
        if self._guardando:
            wx.Bell()
            return
        self._tarea.cancelar()
        self.EndModal(wx.ID_CANCEL)
