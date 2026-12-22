"""Revisión de legibilidad de una ventana: se calcula sola, se recorre y se corrige."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.editor import Editor
from imabraille.gui.panel_revision import PanelRevision, RecorridoHallazgos, punto_de
from imabraille.gui.tarea import Tarea
from imabraille.i18n import _, traducir
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.legibilidad.acciones import Accion, Ajustes, Aplicador, TipoAccion
from imabraille.nucleo.legibilidad.perfiles import PERFILES, Perfil
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.legibilidad.revision import Revision, revisar
from imabraille.nucleo.proceso import Resultado

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class NoAplicable(Exception):
    """La propuesta no se puede aplicar aquí; el mensaje dice por qué y qué hacer."""


class Revisor:
    """Une el panel de revisión con el editor de una ventana.

    En las gráficas, figuras y gráficos estadísticos solo se pueden borrar puntos: el resto se
    decide en su asistente.
    """

    def __init__(self, padre: wx.Window, editor: Editor, principal: "Ventana") -> None:
        self._editor, self._principal = editor, principal
        self.panel = PanelRevision(padre, self._ir, self.aplicar, principal.salida.poner_perfil)
        self.panel.poner_perfil(principal.salida.perfil)
        self._tarea = Tarea(
            self._calcular, lambda: None, self._al_terminar, self._al_fallar, wx.CallAfter)
        self._resultado: Resultado | None = None
        self._pendiente = False  # falta revisar el último resultado
        self._al_primero = False  # ir al primer hallazgo en cuanto se sepa
        self._hecha: Accion | None = None  # propuesta que hay que anunciar al volver a revisar
        editor.al_intro = self.aplicar
        self.empezar()

    # Cálculo.
    def empezar(self) -> None:
        """Hay otro dibujo, o ninguno: quita los hallazgos hasta que haya un resultado."""
        self.cancelar()
        self._resultado, self._pendiente, self._hecha = None, False, None
        self._al_primero = False
        self.panel.vaciar(_("Sin revisar."))
        self._editor.vista.resaltar_hallazgo(None)

    def cancelar(self) -> None:
        self._tarea.cancelar()

    def pedir(self, resultado: Resultado) -> None:
        """Revisa el dibujo calculado o editado, sin parar la ventana."""
        self._resultado, self._pendiente = resultado, True
        self._tarea.pedir(
            PaginaGrafica(resultado.malla, origen=resultado.origen),
            PERFILES[self._principal.salida.perfil])

    def poner_perfil(self, clave: str) -> None:
        """Cambia el perfil en el panel y repite la revisión."""
        self.panel.poner_perfil(clave)
        if self._resultado is not None:
            self.pedir(self._resultado)

    @staticmethod
    def _calcular(pagina: PaginaGrafica, perfil: Perfil) -> tuple[PaginaGrafica, Revision]:
        return pagina, revisar(pagina, perfil)

    def _al_terminar(self, datos: tuple[PaginaGrafica, Revision]) -> None:
        pagina, revision = datos
        self._pendiente = False
        legibilidad = Legibilidad.de(revision)
        self.panel.mostrar(revision.hallazgos, legibilidad, pagina.malla)
        self._resaltar()
        if self._hecha is not None:
            hecha, self._hecha = self._hecha, None
            self.panel.avisar(_("Hecho: {propuesta}. {legibilidad}. Control+Z lo deshace.").format(
                propuesta=traducir(hecha.texto), legibilidad=traducir(legibilidad.texto())))
        elif self.panel.con_foco():  # al deshacer o cambiar el perfil sin salir del panel
            self.panel.avisar(traducir(legibilidad.texto()))
        if self._al_primero:
            self.ir_al_primero()

    def _al_fallar(self, error: Exception) -> None:
        anotar("Error al revisar la legibilidad", error)
        self._pendiente = self._al_primero = False
        self._hecha = None
        self.panel.vaciar(_("No se ha podido revisar la legibilidad."))
        self._resaltar()

    # Recorrido.
    def _motivo(self) -> str:
        """Por qué no se puede usar la revisión ahora, o nada si se puede."""
        if self._resultado is None:
            return _("No hay ningún dibujo que revisar.")
        if self._pendiente:
            return _("La revisión no ha terminado. Espere un momento y repita la acción.")
        return ""

    def mover(self, sentido: int) -> None:
        """Va al hallazgo siguiente (1) o al anterior (-1), en círculo, y lo anuncia."""
        motivo = self._motivo()
        if not motivo and self.panel.recorrido.mover(sentido) is None:
            motivo = _("No hay hallazgos: la legibilidad es de 100.")
        if motivo:
            self.panel.avisar(motivo)
            return
        self.panel.marcar()
        self._ir()
        if wx.Window.FindFocus() is self._editor.vista:
            self._editor.voz.anunciar(self.panel.lista.GetStringSelection())
        else:  # al llegar a la lista, el lector lee el hallazgo elegido
            self.panel.lista.SetFocus()

    def ir_al_primero(self) -> None:
        """Lleva al primer hallazgo, ahora o cuando termine la revisión."""
        self._al_primero = self._pendiente or self._resultado is None
        if not self._al_primero:
            self.panel.recorrido = RecorridoHallazgos(self.panel.recorrido.hallazgos)
            self.mover(1)

    def _ir(self) -> None:
        """Lleva el cursor de la vista al hallazgo elegido y lo resalta."""
        self._resaltar()
        punto = punto_de(self.panel.recorrido.elegido, self._resultado.malla)
        if punto is not None:
            self._editor.situar(punto)

    def _resaltar(self) -> None:
        elegido = self.panel.recorrido.elegido
        self._editor.vista.resaltar_hallazgo(None if elegido is None else elegido.zona)

    # Propuestas.
    def aplicar(self) -> None:
        """Aplica la propuesta del hallazgo elegido o explica por qué no se puede."""
        elegido, motivo = self.panel.recorrido.elegido, self._motivo()
        if not motivo and elegido is None:
            motivo = _("Elija antes un hallazgo de la lista o pulse F2.")
        if motivo:
            self.panel.avisar(motivo)
            return
        try:
            if self._ejecutar(elegido.accion):
                self._hecha = elegido.accion
        except NoAplicable as error:
            self.panel.avisar(str(error))

    def _ejecutar(self, accion: Accion) -> bool:
        """True si ha cambiado el dibujo. Lanza `NoAplicable`."""
        if accion.tipo is TipoAccion.BORRAR:
            self._editor.editar(lambda capa, _g: Aplicador(capa, Ajustes()).aplicar(accion))
            return True
        if accion.tipo is TipoAccion.DIVIDIR:
            wx.CallAfter(self.panel.GetTopLevelParent().repartir)
            return False
        return self._ajustar(accion)

    def _ajustar(self, accion: Accion) -> bool:
        """Las propuestas que cambian cómo se calcula el dibujo."""
        if accion.tipo is TipoAccion.ABRIR:
            raise NoAplicable(
                _("Las claves y las tramas de este dibujo se eligen en su asistente, al crearlo."))
        raise NoAplicable(
            _("El tamaño de este dibujo se decide en su asistente. "
              "Créelo de nuevo con un papel más grande, menos elementos u otra escala."))
