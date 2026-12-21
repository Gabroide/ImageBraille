"""Casillas «Doble cara» y «Numerar páginas», comunes a imprimir y exportar, con su resumen."""

from collections.abc import Callable, Sequence
from dataclasses import replace

import wx

from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.numeracion import ANCHO_MINIMO_NUMERADA, numerar
from imabraille.nucleo.caras import Reparto, hay_texto, repartir
from imabraille.nucleo.configuracion import OpcionesImpresion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.pagina import Pagina


class ControlesCaras:
    """Añade las casillas a la caja. Solo se pueden usar si hay páginas de texto."""

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, documentos: Sequence[Sequence[PaginaBraille]],
        pagina: Pagina, opciones: OpcionesImpresion, al_cambiar: Callable[[], None],
    ) -> None:
        self._documentos, self._pagina, self._al_cambiar = documentos, pagina, al_cambiar
        texto = hay_texto(documentos)
        ancha = pagina.caracteres_por_linea >= ANCHO_MINIMO_NUMERADA
        self.doble = self._casilla(
            padre, caja, _("&Doble cara (solo texto)"), opciones.doble_cara, texto)
        self.numerar = self._casilla(
            padre, caja, _("Numerar pá&ginas"), opciones.numerar, texto and ancha)
        self.aviso = Aviso(padre)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.reparto = self._repartir()
        self.aviso.SetLabelText(traducir(self.reparto.resumen()))

    def _casilla(
        self, padre: wx.Window, caja: wx.Sizer, texto: str, marcada: bool, activa: bool
    ) -> wx.CheckBox:
        casilla = wx.CheckBox(padre, label=texto)
        casilla.SetValue(marcada and activa)
        casilla.Enable(activa)
        casilla.Bind(wx.EVT_CHECKBOX, self._cambiar)
        caja.Add(casilla, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        return casilla

    def _repartir(self) -> Reparto:
        documentos = self._documentos
        if self.numerar.GetValue():
            ancho, alto = self._pagina.caracteres_por_linea, self._pagina.lineas_por_pagina
            documentos = [numerar(paginas, ancho, alto) for paginas in documentos]
        return repartir(documentos, self.doble.GetValue())

    def _cambiar(self, _evento: wx.CommandEvent) -> None:
        self.reparto = self._repartir()
        self.aviso.avisar(self.reparto.resumen())
        self._al_cambiar()

    def recordar(self, opciones: OpcionesImpresion) -> OpcionesImpresion:
        """Opciones con lo elegido; una casilla desactivada conserva su valor anterior."""
        return replace(
            opciones,
            doble_cara=self.doble.GetValue() if self.doble.IsEnabled() else opciones.doble_cara,
            numerar=self.numerar.GetValue() if self.numerar.IsEnabled() else opciones.numerar)


class DialogoCaras(wx.Dialog):
    """Opciones del trabajo para Index al exportar. Al aceptar, `controles` tiene el reparto."""

    def __init__(
        self, padre: wx.Window, paginas: Sequence[PaginaBraille], pagina: Pagina,
        opciones: OpcionesImpresion,
    ) -> None:
        super().__init__(padre, title=_("Opciones del trabajo para impresora Index"))
        caja = wx.BoxSizer(wx.VERTICAL)
        self.controles = ControlesCaras(self, caja, [paginas], pagina, opciones, self.Layout)
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.controles.doble.SetFocus()
