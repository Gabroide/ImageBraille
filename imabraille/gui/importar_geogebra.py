"""Apertura de un archivo de GeoGebra en el asistente de figuras o en el de gráficas."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.geometria.asistente_figura import nueva_figura
from imabraille.gui.graficas.asistente import nueva_grafica
from imabraille.i18n import _, traducir
from imabraille.nucleo.importacion.geogebra import importar_geogebra

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def abrir_geogebra(principal: "Ventana", ruta: Path) -> None:
    """Dice qué no se ha importado y abre el asistente con lo demás."""
    try:
        with wx.BusyCursor():
            importacion = importar_geogebra(ruta)
    except (OSError, ValueError) as error:
        mostrar_error(principal, _("No se puede abrir el archivo de GeoGebra"), error)
        return
    if importacion.avisos:
        wx.MessageBox(
            "\n".join(map(traducir, importacion.avisos)), _("Importar de GeoGebra"),
            wx.OK | wx.ICON_INFORMATION, principal)
    abrir = nueva_grafica if importacion.funciones else nueva_figura
    abrir(principal, importacion)
