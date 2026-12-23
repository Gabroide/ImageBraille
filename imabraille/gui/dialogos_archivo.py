"""Diálogos comunes: elegir archivos, explicar sus errores y confirmar que se pierden ediciones."""

from collections.abc import Sequence
from pathlib import Path

import wx

from imabraille.i18n import _, traducir
from imabraille.impresion.exportadores import Formato, completar_ruta
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.proyecto import EXTENSION

TIPOS_PROYECTO = _("Proyecto de ImaBraille ({patron})|{patron}").format(patron=f"*{EXTENSION}")
TIPOS_TEXTO = _("Texto (*.txt)|*.txt")
TIPOS_TEXTO_Y_BRAILLE = "|".join((
    _("Texto y braille (*.txt;*.brf;*.bra)|*.txt;*.brf;*.bra"), TIPOS_TEXTO,
    _("Braille ASCII (*.brf)|*.brf"), _("Braille español (*.bra)|*.bra")))


def elegir_ruta(
    padre: wx.Window, titulo: str, tipos: str, propuesto: str | None = None
) -> Path | None:
    """Ruta elegida. Con un nombre propuesto, el archivo se va a escribir."""
    estilo = wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
    if propuesto is not None:
        estilo = wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
    with wx.FileDialog(
        padre, titulo, defaultFile=propuesto or "", wildcard=tipos, style=estilo
    ) as dialogo:
        return Path(dialogo.GetPath()) if dialogo.ShowModal() == wx.ID_OK else None


def elegir_exportacion(
    padre: wx.Window, titulo: str, nombre: str, formatos: Sequence[Formato]
) -> tuple[Path, Formato] | None:
    """Ruta con extensión y formato elegidos."""
    tipos = "|".join(f"{_(f.nombre)} (*{f.extension})|*{f.extension}" for f in formatos)
    with wx.FileDialog(
        padre, titulo, defaultFile=nombre, wildcard=tipos,
        style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
    ) as dialogo:
        if dialogo.ShowModal() != wx.ID_OK:
            return None
        elegida = Path(dialogo.GetPath())
        tipo = formatos[dialogo.GetFilterIndex()]
    ruta, formato = completar_ruta(elegida, formatos, tipo)
    # Windows solo ha preguntado por el nombre que se escribió.
    if ruta != elegida and ruta.exists() and wx.MessageBox(
        _("«{archivo}» ya existe. ¿Quiere sustituirlo?").format(archivo=ruta.name), titulo,
        wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, padre,
    ) != wx.YES:
        return None
    return ruta, formato


def confirmar_perder_edicion(padre: wx.Window, edicion: CapaEdicion) -> bool:
    """Pregunta, si hay puntos editados a mano, antes de un cambio que los borra."""
    if not (edicion.borrados or edicion.anadidos):
        return True
    return wx.MessageBox(
        _("Cambiar el papel, la distancia o el tamaño borra los puntos editados a mano. ¿Continuar?"),
        _("Confirmar"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, padre) == wx.YES


def preguntar_guardar(padre: wx.Window, pregunta: str) -> int:
    """`wx.ID_YES` para guardar los cambios, `wx.ID_NO` para perderlos o `wx.ID_CANCEL`."""
    with wx.MessageDialog(
        padre, pregunta, _("Cambios sin guardar"), wx.YES_NO | wx.CANCEL | wx.ICON_WARNING,
    ) as dialogo:
        dialogo.SetYesNoCancelLabels(_("&Guardar"), _("&No guardar"), _("&Cancelar"))
        return dialogo.ShowModal()


def mostrar_error(padre: wx.Window, titulo: str, error: Exception) -> None:
    """Mensaje con la causa del error y qué hacer."""
    texto = explicar_archivo(error) if isinstance(error, OSError) else error
    wx.MessageBox(traducir(texto), titulo, wx.OK | wx.ICON_ERROR, padre)
