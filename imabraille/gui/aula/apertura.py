"""Abre en su ventana una ficha o una copia de un trabajo de la biblioteca."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.apertura import abrir_dibujo
from imabraille.gui.aula.editor_ficha import TIPOS_FICHA, EditorFicha
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.i18n import _
from imabraille.nucleo.biblioteca.contenido import Contenido
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.fichas.formato import abrir_ficha
from imabraille.nucleo.fichas.modelo import Ficha, MaterialIncrustado
from imabraille.nucleo.proyecto import EstadoDibujo

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


def abrir_editor(
    principal: "Ventana", elegir: bool = False, ruta: Path | None = None
) -> None:
    """Muestra una ficha nueva, la de esa `ruta` o, con `elegir`, la que elija el usuario."""
    ficha = None
    if elegir:
        ruta = elegir_ruta(principal, _("Abrir ficha"), TIPOS_FICHA)
        if ruta is None:
            return
    try:
        if ruta is not None:
            ficha = abrir_ficha(ruta)
        EditorFicha(principal, ficha, ruta).Show()
    except ValueError as error:  # también un papel que no está entre los disponibles
        mostrar_error(principal, _("No se puede abrir la ficha"), error)


def abrir_contenido(
    principal: "Ventana", contenido: Contenido, entrada: Entrada | None = None
) -> None:
    """Muestra una copia del trabajo en la ventana que le corresponde.

    Con `entrada`, al guardarla en la biblioteca se propone una versión nueva de esa.
    """
    if isinstance(contenido, EstadoDibujo):
        abrir_dibujo(principal, contenido, None, entrada)
    elif not isinstance(contenido, Ficha):
        principal.archivo.mostrar_copia(contenido, entrada)
    else:
        try:
            editor = EditorFicha(principal, contenido)
        except ValueError as error:
            mostrar_error(principal, _("No se puede abrir la ficha"), error)
            return
        if entrada is not None:
            editor.poner_entrada(entrada)
        editor.Show()


def usar_en_ficha(padre: wx.Window, principal: "Ventana", material: MaterialIncrustado) -> None:
    """Añade un ejercicio con el material a una ficha abierta o a una nueva."""
    editores = [v for v in principal.GetChildren() if isinstance(v, EditorFicha)]
    lugar = len(editores)
    if editores:
        with wx.SingleChoiceDialog(
            padre, _("¿En qué ficha?"), _("Usar en una ficha"),
            [*(e.GetTitle() for e in editores), _("Una ficha nueva")],
        ) as dialogo:
            dialogo.SetSelection(lugar - 1)  # la última que se abrió
            if dialogo.ShowModal() != wx.ID_OK:
                return
            lugar = dialogo.GetSelection()
    editor = editores[lugar] if lugar < len(editores) else EditorFicha(principal)
    editor.Show()
    editor.Raise()
    editor.anadir(material)
