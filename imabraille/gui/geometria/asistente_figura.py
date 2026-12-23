"""Asistente de figuras del menú Matemáticas: plano, elementos y propiedades."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogo_pasos import DialogoPasos
from imabraille.gui.geometria.dialogo_elemento import DialogoElemento
from imabraille.gui.geometria.pasos_figura import PanelElementos, PanelPlano, PanelPropiedades
from imabraille.gui.geometria.recorrido_figura import Paso, RecorridoFigura
from imabraille.gui.geometria.ventana_figura import VentanaFigura
from imabraille.gui.graficas.controles import PanelPaso
from imabraille.i18n import _
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.importacion.geogebra import ImportacionGeogebra

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def nueva_figura(
    principal: "Ventana", importacion: ImportacionGeogebra | None = None
) -> None:
    """Abre el asistente, vacío o con lo importado, y, si se termina, la figura en su ventana."""
    with AsistenteFigura(principal, importacion) as asistente:
        if asistente.ShowModal() != wx.ID_OK:
            return
        terminada = asistente.recorrido.terminada
    VentanaFigura(principal, terminada).mostrar()


class AsistenteFigura(DialogoPasos):
    """Termina con `wx.ID_OK` y la figura en `recorrido.terminada`."""

    def __init__(
        self, principal: "Ventana", importacion: ImportacionGeogebra | None = None,
        padre: wx.Window | None = None,
    ) -> None:
        super().__init__(
            principal, _("Nueva figura"), RecorridoFigura(
                principal.pagina, principal.formulas, principal.archivo.idiomas.tabla,
                importacion), padre)

    def crear_paneles(self, cuerpo: wx.Window) -> dict[Paso, PanelPaso]:
        recorrido = self.recorrido
        return {
            Paso.PLANO: PanelPlano(cuerpo, recorrido),
            Paso.ELEMENTOS: PanelElementos(cuerpo, recorrido, self._abrir, self.avisar),
            Paso.PROPIEDADES: PanelPropiedades(cuerpo, recorrido, self.avisar),
        }

    def _abrir(self, indice: int | None) -> DialogoElemento:
        return DialogoElemento(self, self.principal.apariencia, self.recorrido, indice)

    @property
    def estado(self) -> EstadoFigura:
        """Lo que ha elegido el usuario, si se terminó."""
        return self.recorrido.terminada.estado

    def terminar(self) -> None:
        """La figura ya está dibujada desde el paso anterior."""
