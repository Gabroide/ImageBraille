"""Diálogos con los datos de un grupo y de un alumno."""

from collections.abc import Callable, Sequence
from typing import Any

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.i18n import _
from imabraille.nucleo.aula.alumnado import MAX_NOMBRE, MAX_NOTAS, Alumno, Grupo
from imabraille.nucleo.aula.base_datos import ErrorAula
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.legibilidad.perfiles import NOMBRES, PERFIL_PREDETERMINADO


class _DialogoDatos(wx.Dialog):
    """`guardar` recibe los datos y puede lanzar `ErrorAula` u `OSError`: el diálogo sigue abierto.

    Al aceptar, `guardado` es lo que ha devuelto.
    """

    def __init__(self, padre: wx.Window, titulo: str, guardar: Callable[[Any], Any]) -> None:
        super().__init__(padre, title=titulo)
        self._guardar, self.guardado = guardar, None
        self._caja = wx.BoxSizer(wx.VERTICAL)
        self._crear_campos()
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        self._caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.Bind(wx.EVT_BUTTON, self._aceptar, id=wx.ID_OK)
        self.SetSizerAndFit(self._caja)
        self.CentreOnParent()
        self.nombre.SetFocus()

    def _agregar(self, etiqueta: str, clase: type[wx.Window], **opciones: Any) -> Any:
        """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
        self._caja.Add(wx.StaticText(self, label=etiqueta), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        control = clase(self, **opciones)
        self._caja.Add(control, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return control

    def _texto(self, etiqueta: str, valor: str, maximo: int) -> wx.TextCtrl:
        campo = self._agregar(etiqueta, wx.TextCtrl, value=valor, size=(420, -1))
        campo.SetMaxLength(maximo)
        return campo

    def _crear_campos(self) -> None:
        raise NotImplementedError

    def leer(self) -> Any:
        """Lo que hay en los campos. Lanza `ErrorAula`."""
        raise NotImplementedError

    def _aceptar(self, _evento: wx.CommandEvent) -> None:
        try:
            self.guardado = self._guardar(self.leer())
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se puede guardar"), error)
            self.nombre.SetFocus()
            return
        self.EndModal(wx.ID_OK)


class DialogoGrupo(_DialogoDatos):
    """Datos de un grupo nuevo, si `grupo` es None, o de uno que ya existe."""

    def __init__(
        self, padre: wx.Window, grupo: Grupo | None, guardar: Callable[[Grupo], Grupo]
    ) -> None:
        self._grupo = grupo
        super().__init__(padre, _("Editar grupo") if grupo else _("Añadir grupo"), guardar)

    def _crear_campos(self) -> None:
        grupo = self._grupo
        self.nombre = self._texto(_("&Nombre del grupo:"), grupo.nombre if grupo else "", MAX_NOMBRE)
        self.curso = self._texto(_("&Curso (opcional):"), grupo.curso if grupo else "", MAX_NOMBRE)
        self.asignatura = self._texto(
            _("A&signatura (opcional):"), grupo.asignatura if grupo else "", MAX_NOMBRE)

    def leer(self) -> Grupo:
        """Lo que hay en los campos. Lanza `ErrorAula`."""
        return Grupo(
            self.nombre.GetValue(), self.curso.GetValue(), self.asignatura.GetValue(),
            self._grupo is not None and self._grupo.archivado,
            None if self._grupo is None else self._grupo.id)


class DialogoAlumno(_DialogoDatos):
    """Datos de un alumno nuevo, si `alumno` es None, o de uno que ya existe."""

    def __init__(
        self, padre: wx.Window, alumno: Alumno | None, grupos: Sequence[Grupo], grupo: Grupo,
        tabla: Tabla, guardar: Callable[[Alumno], Alumno],
    ) -> None:
        """`grupo` y `tabla` son los que se proponen si es nuevo."""
        self._alumno = alumno
        self._grupos, self._grupo, self._tabla = grupos, grupo, tabla
        super().__init__(padre, _("Editar alumno") if alumno else _("Añadir alumno"), guardar)

    def _crear_campos(self) -> None:
        alumno = self._alumno
        self.nombre = self._texto(_("&Nombre o alias:"), alumno.nombre if alumno else "", MAX_NOMBRE)
        self.grupo = self._agregar(
            _("&Grupo:"), wx.Choice, choices=[str(g.texto()) for g in self._grupos])
        elegido = alumno.grupo.id if alumno else self._grupo.id
        self.grupo.SetSelection([g.id for g in self._grupos].index(elegido))
        self.tabla = self._agregar(
            _("Tabla &braille:"), wx.Choice, choices=[_(t.nombre) for t in Tabla])
        self.tabla.SetSelection(list(Tabla).index(alumno.tabla if alumno else self._tabla))
        self.perfil = self._agregar(
            _("&Perfil de lector:"), wx.Choice,
            choices=[_(nombre).capitalize() for nombre in NOMBRES.values()])
        perfil = alumno.perfil if alumno else PERFIL_PREDETERMINADO
        self.perfil.SetSelection(list(NOMBRES).index(perfil))
        self.notas = self._texto(
            _("N&otas breves (opcional; sin datos de salud ni de contacto):"),
            alumno.notas if alumno else "", MAX_NOTAS)

    def leer(self) -> Alumno:
        """Lo que hay en los campos. Lanza `ErrorAula`."""
        return Alumno(
            self.nombre.GetValue(), self._grupos[self.grupo.GetSelection()],
            list(Tabla)[self.tabla.GetSelection()], list(NOMBRES)[self.perfil.GetSelection()],
            self.notas.GetValue(), None if self._alumno is None else self._alumno.id)
