"""Diálogo «Alumnado» del menú Aula: árbol de grupos y alumnos."""

import sqlite3
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import wx

from imabraille.gui.aula.dialogos_datos import DialogoAlumno, DialogoGrupo
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.teclas import es_intro
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, ngettext, traducir
from imabraille.nucleo.aula.alumnado import (
    Alumno, Grupo, Rastro, borrar_alumno, exportar_alumno, guardar_alumno, guardar_grupo,
    leer_alumnos, leer_grupos, rastro_de,
)
from imabraille.nucleo.aula.base_datos import ErrorAula, conectar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

TIPOS_JSON = _("Datos legibles (*.json)|*.json")


def texto_borrado(alumno: Alumno, rastro: Rastro) -> str:
    """Lo que se borrará, para confirmarlo."""
    partes = [
        _("Se borrará a {alumno}: su nombre, su tabla, su perfil y sus notas.").format(
            alumno=traducir(alumno.fila()))]
    if rastro.anotaciones:
        partes.append(ngettext(
            "También {n} anotación del registro de impresiones.",
            "También {n} anotaciones del registro de impresiones.",
            rastro.anotaciones).format(n=rastro.anotaciones))
    else:
        partes.append(_("No tiene anotaciones en el registro de impresiones."))
    if rastro.copias:
        partes.append(ngettext(
            "También {n} copia exacta de lo impreso.", "También {n} copias exactas de lo impreso.",
            len(rastro.copias)).format(n=len(rastro.copias)))
    return " ".join((*partes, _("No se puede deshacer. ¿Borrar?")))


class DialogoAlumnado(wx.Dialog):
    """Cada cambio se guarda al momento."""

    def __init__(self, principal: "Ventana") -> None:
        super().__init__(
            principal, title=_("Alumnado"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal = principal
        self._grupos: list[Grupo] = []
        caja = wx.BoxSizer(wx.VERTICAL)
        caja.Add(wx.StaticText(self, label=_("Grupos &y alumnos:")), 0, wx.LEFT | wx.TOP, 8)
        self.arbol = wx.TreeCtrl(
            self, size=(620, 320), style=wx.TR_HIDE_ROOT | wx.TR_HAS_BUTTONS
            | wx.TR_LINES_AT_ROOT | wx.TR_SINGLE | wx.BORDER_SIMPLE)
        caja.Add(self.arbol, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        botones = wx.WrapSizer()
        self.nuevo_grupo = self._boton(botones, _("Añadir &grupo…"), self._anadir_grupo)
        self.nuevo_alumno = self._boton(botones, _("Añadir &alumno…"), self._anadir_alumno)
        self.editar = self._boton(botones, _("&Editar…"), self._editar)
        self.archivar = self._boton(botones, _("Archi&var grupo"), self._archivar)
        self.borrar = self._boton(botones, _("&Borrar alumno…"), self._borrar)
        self.exportar = self._boton(botones, _("E&xportar sus datos…"), self._exportar)
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 4)
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        cierre = wx.StdDialogButtonSizer()
        cierre.AddButton(wx.Button(self, wx.ID_CANCEL, _("&Cerrar")))
        cierre.Realize()
        caja.Add(cierre, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.arbol.Bind(wx.EVT_TREE_SEL_CHANGED, lambda _e: self._activar())
        self.arbol.Bind(wx.EVT_CHAR_HOOK, self._tecla)
        self.arbol.Bind(wx.EVT_LEFT_DCLICK, lambda _e: self._editar())
        self.arbol.SetFocus()

    def _boton(self, caja: wx.Sizer, texto: str, accion: Callable[[], None]) -> wx.Button:
        boton = wx.Button(self, label=texto)
        boton.Bind(wx.EVT_BUTTON, lambda _e: accion())
        caja.Add(boton, 0, wx.ALL, 4)
        return boton

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if es_intro(evento):
            self._editar()
        elif evento.GetKeyCode() == wx.WXK_DELETE and not evento.HasAnyModifiers():
            self._borrar()
        else:
            evento.Skip()

    # Árbol.
    def cargar(self, elegido: Grupo | Alumno | None = None) -> bool:
        """Lee la base y elige ese elemento. False, tras avisar, si no se puede leer."""
        try:
            with conectar() as base:
                grupos, alumnos = leer_grupos(base), leer_alumnos(base)
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se puede leer el alumnado"), error)
            return False
        self._grupos = grupos
        self.arbol.DeleteAllItems()
        raiz = self.arbol.AddRoot("")
        nodos = {}
        for grupo in grupos:
            suyos = [alumno for alumno in alumnos if alumno.grupo.id == grupo.id]
            nodo = nodos[Grupo, grupo.id] = self.arbol.AppendItem(
                raiz, traducir(grupo.fila(len(suyos))), data=grupo)
            for alumno in suyos:
                nodos[Alumno, alumno.id] = self.arbol.AppendItem(
                    nodo, traducir(alumno.fila()), data=alumno)
            if not grupo.archivado:
                self.arbol.Expand(nodo)
        if not grupos:
            self.arbol.AppendItem(raiz, _("No hay ningún grupo. Pulse «Añadir grupo»."))
        primero = self.arbol.GetFirstChild(raiz)[0]
        nodo = primero if elegido is None else nodos.get((type(elegido), elegido.id), primero)
        self.arbol.SelectItem(nodo)
        self.arbol.EnsureVisible(nodo)
        self._activar()
        return True

    def _elegido(self) -> Grupo | Alumno | None:
        nodo = self.arbol.GetSelection()
        return self.arbol.GetItemData(nodo) if nodo.IsOk() else None

    def _activar(self) -> None:
        """Deja activos los botones que sirven para el elemento elegido."""
        elegido = self._elegido()
        es_alumno, es_grupo = isinstance(elegido, Alumno), isinstance(elegido, Grupo)
        self.nuevo_alumno.Enable(any(not grupo.archivado for grupo in self._grupos))
        self.editar.Enable(elegido is not None)
        self.archivar.Enable(es_grupo)
        self.archivar.SetLabel(
            _("Recuperar gr&upo") if es_grupo and elegido.archivado else _("Archi&var grupo"))
        self.borrar.Enable(es_alumno)
        self.exportar.Enable(es_alumno)

    def _terminar(self, texto: str, elegido: Grupo | Alumno | None) -> None:
        """Pone al día el árbol, con el foco en él, y anuncia lo hecho."""
        if self.cargar(elegido):
            self.arbol.SetFocus()
            self.aviso.avisar("")  # para que se lea aunque se repita
            self.aviso.avisar(texto)
            self.Layout()

    # Órdenes.
    @staticmethod
    def _guardador(guardar: Callable[[sqlite3.Connection, Any], Any]) -> Callable[[Any], Any]:
        def ejecutar(datos: Any) -> Any:
            with conectar() as base:
                return guardar(base, datos)

        return ejecutar

    def _pedir(self, dialogo: DialogoGrupo | DialogoAlumno) -> None:
        """Muestra el diálogo de datos, que guarda al aceptar."""
        with dialogo:
            self._principal.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return
            guardado = dialogo.guardado
        self._terminar(_("Guardado: {nombre}.").format(nombre=guardado.nombre), guardado)

    def _pedir_grupo(self, grupo: Grupo | None) -> None:
        self._pedir(DialogoGrupo(self, grupo, self._guardador(guardar_grupo)))

    def _pedir_alumno(self, alumno: Alumno | None) -> None:
        elegido = self._elegido()
        actual = elegido.grupo if isinstance(elegido, Alumno) else elegido
        grupos = [g for g in self._grupos if not g.archivado or alumno and g.id == actual.id]
        if actual not in grupos:
            actual = grupos[0]
        self._pedir(DialogoAlumno(
            self, alumno, grupos, actual, self._principal.archivo.idiomas.tabla,
            self._guardador(guardar_alumno)))

    def _anadir_grupo(self) -> None:
        self._pedir_grupo(None)

    def _anadir_alumno(self) -> None:
        self._pedir_alumno(None)

    def _editar(self) -> None:
        elegido = self._elegido()
        if isinstance(elegido, Alumno):
            self._pedir_alumno(elegido)
        elif elegido is not None:
            self._pedir_grupo(elegido)

    def _archivar(self) -> None:
        grupo = self._elegido()
        nuevo = replace(grupo, archivado=not grupo.archivado)
        try:
            self._guardador(guardar_grupo)(nuevo)
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se puede guardar"), error)
            return
        self._terminar(
            _("Grupo archivado: ya no sale al imprimir ni al exportar.") if nuevo.archivado
            else _("Grupo recuperado."), nuevo)

    def _borrar(self) -> None:
        alumno = self._elegido()
        if not isinstance(alumno, Alumno):
            if alumno is not None:
                self.aviso.avisar(_("Los grupos no se borran: se archivan."))
                self.Layout()
            return
        try:
            with conectar() as base:
                pregunta = texto_borrado(alumno, rastro_de(base, alumno.id))
            if wx.MessageBox(
                pregunta, _("Borrar alumno"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self
            ) != wx.YES:
                return
            with conectar() as base:
                borrar_alumno(base, alumno.id)
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se puede borrar"), error)
            return
        self._terminar(_("Borrado: {nombre}.").format(nombre=alumno.nombre), alumno.grupo)

    def _exportar(self) -> None:
        alumno = self._elegido()
        ruta = elegir_ruta(self, _("Exportar los datos del alumno"), TIPOS_JSON, "datos.json")
        if ruta is None:
            return
        try:
            with conectar() as base:
                exportar_alumno(base, alumno, ruta)
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se pudo exportar"), error)
            return
        self.aviso.avisar(_("Exportado a {archivo}.").format(archivo=ruta.name))
        self.Layout()


def abrir_alumnado(principal: "Ventana") -> None:
    """Muestra el diálogo si se puede leer la base de datos."""
    with DialogoAlumnado(principal) as dialogo:
        principal.apariencia.preparar(dialogo)
        if dialogo.cargar():
            dialogo.ShowModal()
