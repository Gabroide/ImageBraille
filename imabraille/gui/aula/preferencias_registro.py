"""Preferencias del registro de impresiones y borrado de lo antiguo, a mano o al abrir."""

from datetime import date, timedelta
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.controles import agregar, boton, botones_aceptar
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, ngettext, traducir
from imabraille.nucleo.aula.base_datos import ErrorAula, conectar, ruta_base
from imabraille.nucleo.aula.filas_registro import preguntar_limpieza
from imabraille.nucleo.aula.registro import Filtros, borrar_anteriores, consultar, limite_de
from imabraille.nucleo.configuracion import MESES_MAX, OpcionesRegistro
from imabraille.nucleo.errores import anotar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def aplicar_conservacion(principal: "Ventana") -> None:
    """Al abrir el programa, borra lo de otros cursos, o lo que pasa de los meses elegidos, y lo dice."""
    if not ruta_base().is_file():
        return
    try:
        with conectar() as base:
            borradas = borrar_anteriores(base, principal.archivo.registro.conservar, date.today())
    except (ErrorAula, OSError) as error:  # se repite la próxima vez
        anotar("No se pudo borrar lo antiguo del registro de impresiones", error)
        return
    if borradas:
        principal.estado(_texto_borradas(borradas))


def _texto_borradas(cuantas: int) -> str:
    return ngettext(
        "Borrada {n} anotación antigua del registro de impresiones.",
        "Borradas {n} anotaciones antiguas del registro de impresiones.", cuantas).format(n=cuantas)


class DialogoPreferenciasRegistro(wx.Dialog):
    """Guarda las opciones al aceptar; el borrado se hace al momento."""

    def __init__(self, padre: wx.Window, principal: "Ventana") -> None:
        super().__init__(padre, title=_("Preferencias del registro"))
        self._principal = principal
        opciones = principal.archivo.registro
        caja = wx.BoxSizer(wx.VERTICAL)
        self.copias = wx.CheckBox(
            self, label=_("&Guardar una copia exacta de lo que se imprime, para reimprimirlo"))
        self.copias.SetValue(opciones.copias)
        caja.Add(self.copias, 0, wx.ALL, 8)
        self.curso = wx.CheckBox(
            self, label=_("Al empezar cada curso, el 1 de septiembre, borrar lo de c&ursos anteriores"))
        self.curso.SetValue(opciones.por_curso)
        caja.Add(self.curso, 0, wx.ALL, 8)
        self.meses = agregar(
            self, caja, _("&Meses que se conserva; lo anterior se borra al abrir el programa:"),
            wx.SpinCtrl, min=1, max=MESES_MAX, initial=opciones.meses)
        self.meses.Enable(not opciones.por_curso)
        self.curso.Bind(
            wx.EVT_CHECKBOX, lambda _e: self.meses.Enable(not self.curso.GetValue()))
        boton(self, caja, _("&Borrar ahora lo antiguo…"), self._borrar)
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones_aceptar(self, caja, self._aceptar)
        self.SetSizerAndFit(caja)
        principal.apariencia.preparar(self)
        self.CentreOnParent()
        self.copias.SetFocus()

    def _elegidas(self) -> OpcionesRegistro:
        return OpcionesRegistro(
            self.copias.GetValue(), self.curso.GetValue(), self.meses.GetValue())

    def _borrar(self) -> None:
        meses, hoy = self._elegidas().conservar, date.today()
        limite = limite_de(hoy, meses)
        try:
            with conectar() as base:
                cuantas = len(consultar(base, Filtros(hasta=limite - timedelta(days=1))))
            if not cuantas:
                self._avisar(_("No hay nada tan antiguo que borrar."))
                return
            if wx.MessageBox(
                traducir(preguntar_limpieza(cuantas, limite)), _("Borrar del registro"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) != wx.YES:
                return
            with conectar() as base:
                borradas = borrar_anteriores(base, meses, hoy)
        except (ErrorAula, OSError) as error:
            mostrar_error(self, _("No se puede borrar"), error)
            return
        self._avisar(_texto_borradas(borradas))

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")  # para que se lea aunque se repita
        self.aviso.avisar(texto)
        self.Layout()

    def _aceptar(self) -> None:
        self._principal.archivo.registro = self._elegidas()
        self._principal.archivo.guardar_configuracion()
        self.EndModal(wx.ID_OK)
