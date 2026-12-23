"""Lo común a imprimir y exportar: doble cara, numeración y botón «Revisar»."""

from collections.abc import Callable, Sequence
from dataclasses import replace

import wx

from imabraille.gui.aula.selector import SelectorDestinatario
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.aula.destinatario import Destinatario
from imabraille.nucleo.braille.numeracion import ANCHO_MINIMO_NUMERADA, numerar
from imabraille.nucleo.caras import Reparto, hay_texto, repartir
from imabraille.nucleo.configuracion import OpcionesImpresion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.pagina import Pagina

# Con lo que termina un diálogo si se pulsa «Revisar».
ID_REVISAR = wx.ID_VIEW_DETAILS


def boton_revisar(padre: wx.Window, caja: wx.Sizer, terminar: Callable[[int], None]) -> None:
    """Botón que deja el diálogo para ir a los hallazgos de la revisión."""
    boton = wx.Button(padre, label=_("Revisar la legi&bilidad"))
    boton.Bind(wx.EVT_BUTTON, lambda _e: terminar(ID_REVISAR))
    caja.Add(boton, 0, wx.LEFT | wx.TOP, 8)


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
        self._repartir()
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

    def _repartir(self) -> None:
        """Pone `reparto`, el de todo, y `repartos`, el de cada documento por separado."""
        documentos = self._documentos
        if self.numerar.GetValue():
            ancho, alto = self._pagina.caracteres_por_linea, self._pagina.lineas_por_pagina
            documentos = [numerar(paginas, ancho, alto) for paginas in documentos]
        self.reparto = repartir(documentos, self.doble.GetValue())
        self.repartos = [repartir([paginas], self.doble.GetValue()) for paginas in documentos]

    def _cambiar(self, _evento: wx.CommandEvent) -> None:
        self._repartir()
        self.aviso.avisar(self.reparto.resumen())
        self._al_cambiar()

    def poner_documentos(self, documentos: Sequence[Sequence[PaginaBraille]]) -> None:
        """Reparte otras páginas, con las mismas casillas."""
        if documentos is not self._documentos:
            self._documentos = documentos
            self._repartir()
            self.aviso.avisar(self.reparto.resumen())

    def recordar(self, opciones: OpcionesImpresion) -> OpcionesImpresion:
        """Opciones con lo elegido; una casilla desactivada conserva su valor anterior."""
        return replace(
            opciones,
            doble_cara=self.doble.GetValue() if self.doble.IsEnabled() else opciones.doble_cara,
            numerar=self.numerar.GetValue() if self.numerar.IsEnabled() else opciones.numerar)


class DialogoExportar(wx.Dialog):
    """Legibilidad de los gráficos, si los hay, para quién es y caras del texto, si `con_caras`.

    Al aceptar, `reparto` tiene las páginas. Termina con `ID_REVISAR` si se quieren ver los
    hallazgos en vez de exportar.
    """

    def __init__(
        self, padre: wx.Window, paginas: Sequence[PaginaBraille], pagina: Pagina,
        opciones: OpcionesImpresion, con_caras: bool, legibilidad: Legibilidad | None,
        con_revisar: bool, destinatarios: Sequence[Destinatario],
    ) -> None:
        super().__init__(padre, title=_("Opciones de la exportación"))
        caja = wx.BoxSizer(wx.VERTICAL)
        if legibilidad is not None:
            # De solo lectura, para poder llegar a él con el lector.
            caja.Add(wx.StaticText(self, label=_("&Resumen:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
            self.resumen = wx.TextCtrl(
                self, value=f"{traducir(legibilidad.texto())}.", size=(360, -1), style=wx.TE_READONLY)
            caja.Add(self.resumen, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
            if con_revisar:
                boton_revisar(self, caja, self.EndModal)
        self.para = SelectorDestinatario(
            self, caja, destinatarios, [paginas], pagina, legibilidad, self._al_elegir)
        self.controles = ControlesCaras(
            self, caja, [paginas], pagina, opciones, self.Layout) if con_caras else None
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        if legibilidad is not None:
            self.resumen.SetFocus()
        else:
            (self.para.lista if destinatarios else self.controles.doble).SetFocus()

    @property
    def reparto(self) -> Reparto:
        """Las páginas del destinatario, repartidas en hojas."""
        if self.controles is None:
            return repartir(self.para.documentos, doble_cara=False)
        return self.controles.reparto

    def _al_elegir(self) -> None:
        if self.para.legibilidad is not None:
            self.resumen.ChangeValue(f"{traducir(self.para.legibilidad.texto())}.")
        if self.controles is not None:
            self.controles.poner_documentos(self.para.documentos)
        self.Layout()
