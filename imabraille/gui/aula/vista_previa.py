"""Vista previa de una ficha: las páginas de cada versión, con el texto o el dibujo de cada una."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import numpy as np
import wx

from imabraille.gui.aula.controles import agregar, boton
from imabraille.gui.tarea import Tarea
from imabraille.gui.vista import Vista
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.celdas import a_unicode
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.filas import describir_pagina
from imabraille.nucleo.fichas.modelo import Ficha, Version
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.resumen import resumir
from imabraille.nucleo.proceso import Proceso

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_PX_POR_MM = 4


class VistaPrevia(wx.Dialog):
    """Las páginas de la ficha para nadie. Con Control+AvPág y Control+RePág se cambia de página."""

    def __init__(self, padre: wx.Window, principal: "Ventana", ficha: Ficha) -> None:
        super().__init__(
            padre, title=_("Vista previa de la ficha"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal, self._ficha = principal, ficha
        self._hechas: dict[Version, Sequence[PaginaBraille]] = {}
        self._numero = 0  # de la página que se ve, desde 0
        self._tarea = Tarea(
            lambda version: (version, componer(ficha, version)), lambda: None, self._al_terminar,
            self._al_fallar, wx.CallAfter, espera=0)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.version = agregar(
            self, caja, _("&Versión:"), wx.Choice, choices=[_(v.value) for v in Version])
        self.version.SetSelection(0)
        self.version.Bind(wx.EVT_CHOICE, lambda _e: self._pedir())
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        self.texto = agregar(
            self, caja, _("&Contenido de la página:"), wx.TextCtrl, 1, size=(640, 130),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        # El braille y el dibujo se turnan en el mismo hueco.
        self.braille = agregar(
            self, caja, _("&Braille:"), wx.TextCtrl, 2, size=(640, 320),
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP)
        self._etiqueta_braille = self.braille.GetPrevSibling()
        self.vista = Vista(self)
        self.vista.SetMinSize((640, 320))
        self.vista.ver_imagen = False
        self.vista.Bind(wx.EVT_SIZE, self._al_medir)
        self.vista.Disable()  # el dibujo es solo para la vista: sus datos están en el texto
        caja.Add(self.vista, 2, wx.EXPAND | wx.ALL, 4)
        botones = wx.BoxSizer(wx.HORIZONTAL)
        self.anterior = boton(self, botones, _("Página &anterior"), lambda: self.pasar(-1))
        self.siguiente = boton(self, botones, _("Página &siguiente"), lambda: self.pasar(1))
        cerrar = wx.Button(self, wx.ID_CANCEL, _("Ce&rrar"))
        botones.Add(cerrar, 0, wx.ALL, 4)
        caja.Add(botones, 0, wx.EXPAND)
        self.SetSizer(caja)
        self.Bind(wx.EVT_CHAR_HOOK, self._tecla)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._al_destruir)
        principal.apariencia.preparar(self)
        self.vista.Hide()
        self.CentreOnParent()
        self._activar()
        self.version.SetFocus()
        wx.CallAfter(self._pedir)

    @property
    def _paginas(self) -> Sequence[PaginaBraille]:
        return self._hechas.get(list(Version)[self.version.GetSelection()], ())

    def _al_destruir(self, evento: wx.WindowDestroyEvent) -> None:
        if evento.GetEventObject() is self:
            self._tarea.cancelar()
        evento.Skip()

    def _tecla(self, evento: wx.KeyEvent) -> None:
        pasos = {wx.WXK_PAGEDOWN: 1, wx.WXK_PAGEUP: -1}.get(evento.GetKeyCode())
        if pasos is not None and evento.GetModifiers() == wx.MOD_CONTROL:
            self.pasar(pasos)
        else:
            evento.Skip()

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.Layout()

    # Páginas de la versión.
    def _pedir(self) -> None:
        """Compone la versión elegida, si no está hecha, y muestra su primera página."""
        if not self:
            return
        self._numero = 0
        if self._paginas:
            self._mostrar()
            return
        self.texto.ChangeValue("")
        self.braille.ChangeValue("")
        self._activar()
        self._avisar(_("Preparando la vista previa…"))
        self._tarea.pedir(list(Version)[self.version.GetSelection()])

    def _al_terminar(self, hecho: tuple[Version, Sequence[PaginaBraille]]) -> None:
        if self:
            self._hechas[hecho[0]] = hecho[1]
            self._mostrar()

    def _al_fallar(self, error: Exception) -> None:
        if not self:
            return
        texto = traducir(error)
        if not isinstance(error, ValueError):
            anotar("Error al componer la ficha", error)
            texto = _("No se puede componer la ficha. {error}").format(error=texto)
        self.texto.ChangeValue(texto)
        self._avisar(texto)

    def pasar(self, pasos: int) -> None:
        """Página siguiente (1) o anterior (-1), que se anuncia."""
        if not self._paginas:
            return
        destino = self._numero + pasos
        if 0 <= destino < len(self._paginas):
            self._numero = destino
            self._mostrar()
        else:
            self._avisar(
                _("Ya es la primera página.") if pasos < 0 else _("Ya es la última página."))

    def _activar(self) -> None:
        # En los extremos no se desactivan: el botón pulsado perdería el foco.
        for control in (self.anterior, self.siguiente):
            control.Enable(len(self._paginas) > 1)

    def _mostrar(self) -> None:
        hoja = self._paginas[self._numero]
        es_grafica = isinstance(hoja, PaginaGrafica)
        for control in (self.braille, self._etiqueta_braille):
            control.Show(not es_grafica)
        self.vista.Show(es_grafica)
        self.Layout()
        if es_grafica:
            self.texto.ChangeValue(self._datos_grafico(hoja))
            self._dibujar(hoja)
        else:
            self.texto.ChangeValue("\n".join(hoja.tinta))
            self.braille.ChangeValue("\n".join(map(a_unicode, hoja.lineas)))
        self._activar()
        self._avisar(describir_pagina(hoja, self._numero + 1, len(self._paginas)))

    def _datos_grafico(self, hoja: PaginaGrafica) -> str:
        """Puntuación de legibilidad y lo que no ha cabido en el dibujo."""
        legibilidad = resumir([hoja], PERFILES[self._principal.salida.perfil])
        return "\n".join((
            f"{traducir(legibilidad.texto())}.",
            *(traducir(p.aviso) for p in hoja.origen.pendientes)))

    def _dibujar(self, hoja: PaginaGrafica) -> None:
        malla, distancia = hoja.malla, hoja.malla.pagina.distancia_mm
        alto, ancho = (
            round((n - 1) * distancia * _PX_POR_MM) for n in (malla.filas, malla.columnas))
        proceso = Proceso(np.full((alto, ancho, 3), 255, np.uint8), malla.pagina)
        self.vista.poner_imagen(proceso.imagen, proceso.encaje)
        self.vista.poner_resultado(malla, Conversion(malla, {}, ()), proceso.encaje, None)

    def _al_medir(self, evento: wx.SizeEvent) -> None:
        """La página entera cabe siempre en su hueco."""
        self.vista.ajustar()
        evento.Skip()
