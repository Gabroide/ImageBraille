"""Asistente de gráficos estadísticos del menú Matemáticas: datos, opciones y resumen."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogo_pasos import DialogoPasos
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.estadistica.pasos_estadistica import PanelDatos, PanelGrafico, PanelResumen
from imabraille.gui.estadistica.recorrido_estadistica import Paso, RecorridoEstadistica
from imabraille.gui.estadistica.ventana_estadistica import VentanaEstadistica
from imabraille.gui.graficas.controles import PanelPaso
from imabraille.i18n import _
from imabraille.nucleo.estadistica.datos import (
    EXTENSIONES_LIBRO, EXTENSIONES_TEXTO, ErrorEstadistica, hojas_de,
)
from imabraille.nucleo.estadistica.entrada import DatosEscritos, importar
from imabraille.nucleo.estadistica.estado import EstadoEstadistica

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_PATRON = ";".join(f"*{e}" for e in (*EXTENSIONES_TEXTO, *EXTENSIONES_LIBRO))
_TIPOS = _("Datos ({patron})|{patron}").format(patron=_PATRON)


def nuevo_grafico(principal: "Ventana") -> None:
    """Abre el asistente y, si se termina, el gráfico en su ventana."""
    with AsistenteEstadistica(principal) as asistente:
        if asistente.ShowModal() != wx.ID_OK:
            return
        terminado = asistente.recorrido.terminado
    VentanaEstadistica(principal, terminado).mostrar()


class AsistenteEstadistica(DialogoPasos):
    """Termina con `wx.ID_OK` y el gráfico en `recorrido.terminado`."""

    con_formulas = False

    def __init__(self, principal: "Ventana", padre: wx.Window | None = None) -> None:
        super().__init__(
            principal, _("Nuevo gráfico estadístico"),
            RecorridoEstadistica(
                principal.pagina, principal.formulas, principal.archivo.idiomas.tabla), padre)

    def crear_paneles(self, cuerpo: wx.Window) -> dict[Paso, PanelPaso]:
        recorrido = self.recorrido
        return {
            Paso.DATOS: PanelDatos(cuerpo, recorrido, self._importar, self.avisar),
            Paso.GRAFICO: PanelGrafico(cuerpo, recorrido, self.avisar),
            Paso.RESUMEN: PanelResumen(cuerpo, recorrido, self.avisar),
        }

    def _importar(self) -> DatosEscritos | None:
        """Los datos del archivo elegido, o None si se cancela o no se puede leer."""
        if self.recorrido.empezado and wx.MessageBox(
            _("Los datos del archivo sustituirán a los escritos. ¿Continuar?"), _("Confirmar"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self,
        ) != wx.YES:
            return None
        ruta = elegir_ruta(self, _("Importar datos"), _TIPOS)
        if ruta is None:
            return None
        try:
            hoja = None
            if ruta.suffix.lower() in EXTENSIONES_LIBRO:
                hoja = self._elegir_hoja(ruta)
                if hoja is None:
                    return None
            with wx.BusyCursor():
                return importar(ruta, hoja)
        except (OSError, ErrorEstadistica) as error:
            mostrar_error(self, _("No se pueden importar los datos"), error)
            return None

    def _elegir_hoja(self, ruta: Path) -> str | None:
        """La única hoja o la que elija el usuario. None si cancela."""
        hojas = hojas_de(ruta)
        if len(hojas) == 1:
            return hojas[0]
        if not hojas:
            raise ErrorEstadistica(_("El libro no tiene hojas con datos"))
        with wx.SingleChoiceDialog(
            self, _("Hoja con los datos:"), _("Elegir hoja"), hojas
        ) as dialogo:
            return dialogo.GetStringSelection() if dialogo.ShowModal() == wx.ID_OK else None

    @property
    def estado(self) -> EstadoEstadistica:
        """Lo que ha elegido el usuario, si se terminó."""
        return self.recorrido.terminado.estado

    def terminar(self) -> None:
        """El gráfico ya está dibujado desde el paso anterior."""
