"""Selector «Para:» de los diálogos de imprimir y exportar."""

from collections.abc import Callable, Sequence
from itertools import chain

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.aula.base_datos import ErrorAula
from imabraille.nucleo.aula.destinatario import (
    Destinatario, Documentos, adaptar, leer_destinatarios, nombrar,
)
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.resumen import Legibilidad, resumir
from imabraille.nucleo.pagina import Pagina


def pedir_destinatarios(padre: wx.Window) -> list[Destinatario]:
    """Grupos y alumnos; ninguno, tras avisar, si no se pueden leer: así se puede imprimir igual."""
    try:
        return leer_destinatarios()
    except (ErrorAula, OSError) as error:
        mostrar_error(padre, _("No se puede leer el alumnado"), error)
        return []


class SelectorDestinatario:
    """Añade la lista a la caja. `documentos` y `legibilidad` son los del destinatario elegido.

    Sin lista de `destinatarios` no se muestra: las páginas ya están hechas para alguien.
    """

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, destinatarios: Sequence[Destinatario] | None,
        documentos: Documentos, pagina: Pagina, legibilidad: Legibilidad | None,
        al_cambiar: Callable[[], None],
    ) -> None:
        self._padre, self._pagina, self._al_cambiar = padre, pagina, al_cambiar
        visible, destinatarios = destinatarios is not None, destinatarios or ()
        self._destinatarios = destinatarios
        self._original = documentos, legibilidad
        self._hechos: dict[int, tuple[Documentos, Legibilidad | None, str]] = {}
        self.documentos, self.legibilidad = documentos, legibilidad
        # Sin tecla de atajo: sus letras ya son de otros controles del diálogo de imprimir.
        etiqueta = wx.StaticText(padre, label=_("Para:"))
        caja.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.lista = wx.Choice(
            padre, choices=[_("ninguno"), *(traducir(nombrar(d)) for d in destinatarios)])
        self.lista.SetSelection(0)
        self.lista.Enable(bool(destinatarios))
        self.lista.Bind(wx.EVT_CHOICE, self._cambiar)
        caja.Add(self.lista, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        for control in (etiqueta, self.lista):
            control.Show(visible)
        self.aviso = Aviso(padre)
        if destinatarios:
            self.aviso.SetMinSize(padre.FromDIP(wx.Size(420, 50)))
        caja.Add(self.aviso, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)

    @property
    def elegido(self) -> Destinatario | None:
        """Para quién es, o None."""
        posicion = self.lista.GetSelection()
        return self._destinatarios[posicion - 1] if posicion > 0 else None

    def _preparar(self, alumno: Alumno) -> tuple[Documentos, Legibilidad | None, str]:
        """Páginas, legibilidad y aviso para el alumno; se guardan por si se vuelve a él."""
        if alumno.id not in self._hechos:
            documentos, legibilidad = self._original
            with wx.BusyCursor():
                adaptacion = adaptar(documentos, alumno, self._pagina)
                if legibilidad is not None:
                    legibilidad = resumir(
                        chain.from_iterable(adaptacion.documentos), PERFILES[alumno.perfil])
            self._hechos[alumno.id] = (
                adaptacion.documentos, legibilidad, traducir(adaptacion.aviso))
        return self._hechos[alumno.id]

    def _cambiar(self, _evento: wx.CommandEvent) -> None:
        elegido, aviso = self.elegido, ""
        self.documentos, self.legibilidad = self._original
        if isinstance(elegido, Alumno):
            try:
                self.documentos, self.legibilidad, aviso = self._preparar(elegido)
            except ErrorTraduccion as error:
                self.lista.SetSelection(0)
                mostrar_error(self._padre, _("No se puede traducir a braille"), error)
        elif elegido is not None:
            aviso = _("Para un grupo no cambian la tabla braille ni el perfil.")
        self.aviso.avisar(aviso)
        self._al_cambiar()
