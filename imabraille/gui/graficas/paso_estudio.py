"""Paso del asistente con el estudio de las funciones, calculado en un hilo, en un árbol."""

from collections.abc import Callable

import wx

from imabraille.gui.arbol_secciones import ETIQUETA, ArbolSecciones
from imabraille.gui.graficas.controles import PanelPaso
from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.gui.tarea import Tarea
from imabraille.i18n import _, interfaz
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.funciones.estudio_grafica import (
    EstudioGrafica,
    estudiar_grafica,
    redactar_grafica,
)
from imabraille.nucleo.funciones.modelo import Grafica
from imabraille.nucleo.pagina import Pagina


class PanelEstudio(PanelPaso):
    """Un nodo por apartado, con sus frases dentro. Si hay varias funciones, uno por cada una."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, pagina: Pagina,
        avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido)
        self._avisar = avisar
        self._pedida: Grafica | None = None  # la que se está calculando
        self.arbol = self.agregar(
            _("Estudio {teclas}:").format(teclas=ETIQUETA), ArbolSecciones, 1,
            avisar=avisar, todo=_("todo el estudio"))
        self.tarea = Tarea(
            lambda grafica: (grafica, estudiar_grafica(grafica, pagina)), lambda: None,
            self._al_terminar, self._al_fallar, wx.CallAfter, espera=0)

    def entrar(self) -> wx.Window:
        estudio, grafica = self.recorrido.estudio(), self.recorrido.grafica()
        if estudio is not None:
            self._mostrar(estudio)
            return self.arbol
        self.arbol.poner_mensaje(_("Calculando el estudio…"))
        wx.CallAfter(self._avisar, _("Calculando el estudio. Puede tardar unos segundos."))
        if grafica != self._pedida:
            self._pedida = grafica
            self.tarea.pedir(grafica)
        return self.arbol

    def reescribir(self) -> None:
        estudio = self.recorrido.estudio()
        if estudio is not None:
            self._mostrar(estudio)

    def _al_terminar(self, resultado: tuple[Grafica, EstudioGrafica]) -> None:
        self._pedida = None
        self.recorrido.poner_estudio(*resultado)
        if self.IsShown():
            cuantos = self._mostrar(resultado[1])
            aviso = (
                _("Estudio terminado. Funciones y puntos de corte: {n}.") if resultado[0].varias
                else _("Estudio terminado. Apartados: {n}."))
            self._avisar(aviso.format(n=cuantos))

    def _al_fallar(self, error: Exception) -> None:
        anotar("Error al estudiar las funciones", error)
        if not self:  # el asistente ya se ha cerrado
            return
        self._pedida = None
        if self.IsShown():
            self.arbol.poner_mensaje(_("No se pudo hacer el estudio"))
            self._avisar(_("No se pudo hacer el estudio. Vuelva atrás y cambie la función."))

    def _mostrar(self, estudio: EstudioGrafica) -> int:
        """Pone el estudio en el árbol y devuelve cuántos nodos tiene."""
        nodos = redactar_grafica(
            self.recorrido.grafica(), estudio, self.recorrido.formulas, interfaz())
        self.arbol.poner(nodos)
        return len(nodos)
