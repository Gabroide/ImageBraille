"""Controles de la ventana de textos: opciones de conversión y áreas de tinta y braille."""

from collections.abc import Callable, Iterable, Sequence
from typing import Any

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, ngettext
from imabraille.nucleo.braille.celdas import CeldaNoValida
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import Representacion, contar
from imabraille.nucleo.documento_braille import LineaBraille, PaginaTexto
from imabraille.nucleo.pagina import Pagina

# Posiciones en la lista de sentidos.
A_BRAILLE, A_TEXTO = 0, 1
_SENTIDOS = (_("Texto a braille"), _("Braille a texto"))


def recuento(texto: str) -> str:
    """«3 líneas, 120 caracteres»."""
    lineas, caracteres = contar(texto)
    return ", ".join((
        ngettext("{n} línea", "{n} líneas", lineas).format(n=lineas),
        ngettext("{n} carácter", "{n} caracteres", caracteres).format(n=caracteres)))


def linea_en(texto: str, posicion: int) -> str:
    """Línea de esa posición del cursor. Windows cuenta cada salto como dos caracteres."""
    lineas = texto.split("\n")
    for linea in lineas:
        if posicion <= len(linea):
            return linea
        posicion -= len(linea) + 2
    return lineas[-1]


def aviso_de_papel(paginas: Sequence[PaginaTexto], pagina: Pagina) -> str:
    """Qué hacer si las páginas no caben en el papel; vacío si caben."""
    ancho, alto = pagina.caracteres_por_linea, pagina.lineas_por_pagina
    if any(len(p.lineas) > alto or any(len(x) > ancho for x in p.lineas) for p in paginas):
        return _(
            "No cabe en el papel actual ({ancho} caracteres por {alto} líneas): "
            "cambie el papel en la ventana principal y vuelva a abrirlo."
        ).format(ancho=ancho, alto=alto)
    return ""


class PanelTexto(desplazable.ScrolledPanel):
    """Se desplaza si con letra grande los controles no caben."""

    def __init__(
        self, padre: wx.Window, al_convertir: Callable[[], None], al_escribir: Callable[[], None]
    ) -> None:
        super().__init__(padre)
        self._representacion = Representacion.UNICODE
        barra = wx.BoxSizer(wx.HORIZONTAL)
        self.tabla = self._agregar(
            barra, 0, _("&Tabla:"), wx.Choice, choices=[_(t.nombre) for t in Tabla])
        self.sentido = self._agregar(barra, 0, _("&Sentido:"), wx.Choice, choices=_SENTIDOS)
        self.representacion = self._agregar(
            barra, 0, _("&Representación del braille:"), wx.Choice,
            choices=[_(r.nombre) for r in Representacion])
        for lista in (self.tabla, self.sentido, self.representacion):
            lista.SetSelection(0)
        convertir = wx.Button(self, label=_("Con&vertir (F5)"))
        barra.Add(convertir, 0, wx.ALIGN_BOTTOM | wx.ALL, 4)
        areas = wx.BoxSizer(wx.HORIZONTAL)
        self.tinta = self._agregar(
            areas, 1, _("Texto en t&inta:"), wx.TextCtrl, size=(300, 300),
            style=wx.TE_MULTILINE)
        self.braille = self._agregar(
            areas, 1, _("Braill&e:"), wx.TextCtrl, size=(300, 300),
            style=wx.TE_MULTILINE | wx.TE_DONTWRAP)
        self.aviso = Aviso(self)
        contenido = wx.BoxSizer(wx.VERTICAL)
        contenido.Add(barra, 0, wx.EXPAND)
        contenido.Add(areas, 1, wx.EXPAND)
        contenido.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(contenido)
        self.SetupScrolling()
        convertir.Bind(wx.EVT_BUTTON, lambda _e: al_convertir())
        self.representacion.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar_representacion())
        self.tinta.Bind(wx.EVT_TEXT, lambda _e: al_escribir())
        self.braille.Bind(wx.EVT_TEXT, lambda _e: al_escribir())

    def _agregar(
        self, disposicion: wx.Sizer, proporcion: int, texto: str,
        clase: type[wx.Window], **opciones: Any,
    ) -> Any:
        """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
        etiqueta = wx.StaticText(self, label=texto)
        control = clase(self, **opciones)
        columna = wx.BoxSizer(wx.VERTICAL)
        columna.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
        columna.Add(control, proporcion, wx.EXPAND | wx.ALL, 4)
        disposicion.Add(columna, proporcion, wx.EXPAND)
        return control

    def avisar(self, texto: str) -> None:
        """Muestra el texto y lo lee el lector de pantalla."""
        self.aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self.aviso.avisar(texto)
        self.Layout()

    def cambiar_area(self) -> None:
        """Lleva el foco a la otra área."""
        (self.tinta if self.braille.HasFocus() else self.braille).SetFocus()

    @staticmethod
    def ir_a_linea(area: wx.TextCtrl, linea: int) -> None:
        """Pone el cursor al principio de la línea (desde 0) y da el foco al área."""
        # Windows cuenta cada salto de línea como dos caracteres.
        anteriores = area.GetValue().split("\n")[:linea]
        posicion = sum(len(texto) + 2 for texto in anteriores)
        area.SetInsertionPoint(posicion)
        area.ShowPosition(posicion)
        area.SetFocus()

    def lineas(self) -> list[LineaBraille] | None:
        """Líneas del área braille, o None tras avisar de un carácter no válido."""
        try:
            return self._representacion.leer(self.braille.GetValue())
        except CeldaNoValida as error:
            mostrar_error(self, _("Braille no válido"), error)
            return None

    def linea_actual(self) -> str:
        """Texto en tinta de la línea en la que está el cursor."""
        return linea_en(self.tinta.GetValue(), self.tinta.GetInsertionPoint())

    def mostrar(self, lineas: Iterable[LineaBraille]) -> str:
        """Las líneas en la representación elegida."""
        return self._representacion.mostrar(lineas)

    def poner_braille(self, lineas: Iterable[LineaBraille]) -> None:
        """Sustituye el área braille."""
        self.braille.ChangeValue(self.mostrar(lineas))

    def _cambiar_representacion(self) -> None:
        nueva = list(Representacion)[self.representacion.GetSelection()]
        lineas = self.lineas()
        if lineas is None:
            self.representacion.SetSelection(list(Representacion).index(self._representacion))
            return
        cursor, modificado = self.braille.GetInsertionPoint(), self.braille.IsModified()
        self._representacion = nueva
        self.braille.ChangeValue(nueva.mostrar(lineas))
        self.braille.SetInsertionPoint(cursor)
        self.braille.SetModified(modificado)
