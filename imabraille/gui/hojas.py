"""Dibujos repartidos en hojas: cortes en la vista, paso de hoja en hoja y reparto de la imagen."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogo_hojas import elegir_hojas
from imabraille.i18n import _, traducir
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.hojas.ajustes import AjustesHojas
from imabraille.nucleo.hojas.division import (
    Division, PaginaGrande, dividir, zonas_indivisibles,
)
from imabraille.nucleo.hojas.recorrido import anuncio, centro, hoja_de, hoja_vecina, resumir
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proceso import Proceso, Resultado

if TYPE_CHECKING:
    from imabraille.gui.editor import Editor
    from imabraille.gui.ventana import Ventana


def division_de(proceso: Proceso, resultado: Resultado) -> Division | None:
    """La misma división con la que se imprime, o None si el dibujo va en una sola hoja."""
    pagina = resultado.malla.pagina
    if not isinstance(pagina, PaginaGrande):
        return None
    return dividir(pagina, zonas_indivisibles(PaginaGrafica(
        resultado.malla, rotulos=proceso.rotulos, encaje=proceso.encaje,
        origen=resultado.origen)))


def cambiar_papel(ventana: "Ventana", pagina: Pagina) -> None:
    """Pasa la imagen a otro papel y avisa si deja de estar repartida."""
    repartido = ventana.proceso.hojas is not None
    ventana.poner_proceso(ventana.proceso.con_pagina(pagina))
    if repartido and ventana.proceso.hojas is None:
        wx.MessageBox(
            _("El dibujo vuelve a una sola hoja: en ese papel no se puede repartir como estaba."),
            _("Repartir en varias hojas"), wx.OK | wx.ICON_INFORMATION, ventana)


def mover_hoja(editor: "Editor", sentido: int) -> None:
    """Lleva el cursor al centro de la hoja siguiente (1) o de la anterior (-1) y la anuncia."""
    vista = editor.vista
    if vista.division is None or vista.cursor is None:
        editor.voz.anunciar(
            _("El dibujo no está repartido en hojas. Use Control+H para repartirlo."))
        return
    hoja, aviso = hoja_vecina(vista.division, vista.cursor, sentido), ""
    if hoja is None:
        hoja = hoja_de(vista.division, vista.cursor)
        aviso = _("No hay más hojas.") + " "
    editor.mover(*centro(hoja), aviso=f"{aviso}{traducir(anuncio(vista.division, hoja))}. ")


def texto_reparto(hojas: AjustesHojas | None, hoja: Pagina) -> str:
    """Lo que se anuncia al terminar de repartir."""
    if hojas is None:
        return _("El dibujo va en una sola hoja.")
    return " ".join((
        traducir(resumir(hojas, hoja)),
        _("Control+Avanzar página y Control+Retroceder página recorren las hojas.")))


def repartir_imagen(ventana: "Ventana") -> None:
    """Pide el reparto de la imagen o del dibujo importado de la ventana principal y lo aplica."""
    proceso, documento = ventana.proceso, ventana.documento
    motivo = ""
    if documento.visible or documento.editando is not None:
        motivo = _("Las imágenes de un documento no se reparten en hojas. Abra la imagen suelta.")
    elif proceso is None:
        motivo = _("No hay ningún dibujo que repartir. Abra una imagen con Control+O.")
    if motivo:
        wx.MessageBox(motivo, _("Repartir en varias hojas"), wx.OK | wx.ICON_INFORMATION, ventana)
        return
    eleccion = elegir_hojas(
        ventana, ventana.apariencia, proceso.hojas, proceso.tamano_en_hoja, proceso.hoja,
        proceso.edicion)
    if eleccion is None:
        return
    hojas, cambia = eleccion
    if cambia:
        # A tamaño real en una hoja, repartir es para ampliar; ya repartido, se conserva.
        real = proceso.tamano_real and (hojas is None or proceso.hojas is not None)
        ventana.poner_proceso(proceso.con_hojas(hojas, real))
        ventana.recalcular()
    else:
        proceso.hojas = hojas
    ventana.vista.SetFocus()
    # Después del anuncio de posición que hace el editor al recibir el foco.
    wx.CallAfter(ventana.avisar, texto_reparto(hojas, proceso.hoja))
