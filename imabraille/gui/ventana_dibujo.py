"""Ventana de un dibujo calculado: editor de puntos, guardar, imprimir y exportar."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import wx

from imabraille.gui.dialogos_archivo import TIPOS_PROYECTO, elegir_ruta, mostrar_error
from imabraille.gui.editor import Editor
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.menus import (
    Elemento, menu_accesibilidad, menu_edicion, menu_linea_braille, menu_zoom, poner_menus,
)
from imabraille.gui.vista import Vista
from imabraille.i18n import _, ngettext, traducir
from imabraille.impresion.exportadores import FORMATOS_IMAGEN
from imabraille.nucleo.apariencia import Apariencia, Paleta
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.proceso import Proceso, Resultado
from imabraille.nucleo.proyecto import EXTENSION, EstadoDibujo, guardar_proyecto

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_PX_POR_MM = 4


class VentanaDibujo(wx.Frame):
    """Base de las ventanas de gráficas, figuras y gráficos estadísticos.

    Usa la apariencia y la impresora de la ventana principal. `que` es «gráfica», «figura»…;
    `titulo`, lo que dibuja; `ruta`, la del proyecto del que se ha abierto, o None si es nueva.
    """

    tecla_zoom = ""  # delante de las de función del zoom, si la ventana las usa para otra cosa
    terminado = _("terminada")  # cómo se anuncia al mostrarla

    def __init__(
        self, principal: "Ventana", que: str, titulo: str, estado: EstadoDibujo,
        malla: MallaPuntos, avisos: Sequence[str], ruta: Path | None,
    ) -> None:
        super().__init__(principal, size=(1150, 800))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal, self._que, self._dibujado = principal, que, titulo
        self._inicial, self._avisos, self._ruta = estado, avisos, ruta
        self._guardado = None if ruta is None else estado
        self._poner_titulo()
        pagina = malla.pagina
        # El editor trabaja sobre una imagen: aquí, una en blanco del tamaño de la malla.
        alto, ancho = (
            round((n - 1) * pagina.distancia_mm * _PX_POR_MM) for n in (malla.filas, malla.columnas))
        self._proceso = Proceso(np.full((alto, ancho, 3), 255, np.uint8), pagina)
        edicion = self._proceso.edicion
        edicion.borrados, edicion.anadidos = estado.borrados, estado.anadidos
        self._resultado = Resultado([], [], Conversion(malla, {}, ()), edicion.aplicar(malla))
        self.CreateStatusBar(2)
        self.SetStatusWidths([-2, -3])
        self.vista = Vista(self)
        self.vista.ver_imagen = False
        self.editor = Editor(
            self.vista, lambda: (self._proceso, self._resultado), self._al_editar,
            self.SetStatusText)
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(self.vista, 1, wx.EXPAND)
        self.SetSizer(disposicion)
        self.Bind(wx.EVT_CLOSE, self._al_cerrar)

    def inicio(self, malla: MallaPuntos) -> tuple[int, int, str]:
        """Fila y columna donde empieza el cursor, y cómo se anuncia el sitio."""
        puntos = np.argwhere(malla.matriz)
        if not len(puntos):  # borrados todos a mano
            return 0, 0, _("Primer punto de la página")
        return int(puntos[0][0]), int(puntos[0][1]), _("Primer punto del dibujo")

    def componer(self, malla: MallaPuntos) -> list[PaginaBraille]:
        """Páginas con los puntos de la malla. Lanza `ErrorTraduccion`."""
        raise NotImplementedError

    def poner_barra(
        self, propios: Mapping[str, Sequence[Elemento]], exportar: Sequence[Elemento] = ()
    ) -> dict[str | Enum, wx.MenuItem]:
        """Barra de menús, con los `propios` de la ventana y sus órdenes de exportar."""
        principal = self._principal
        return poner_menus(self, {
            _("&Archivo"): [
                (wx.ID_SAVE, _("&Guardar proyecto\tCtrl+S"), lambda _e: self.guardar()),
                (wx.ID_SAVEAS, _("Guardar proyecto &como…\tCtrl+Shift+S"),
                 lambda _e: self.guardar(elegir=True)),
                None,
                (wx.ID_ANY, _("&Exportar…\tCtrl+Shift+X"), lambda _e: self.exportar()),
                (wx.ID_ANY, _("Exportar copia en ti&nta…\tCtrl+Shift+E"),
                 lambda _e: self.exportar_copia()),
                *exportar,
                None,
                (wx.ID_PRINT, _("&Imprimir…\tCtrl+P"), lambda _e: self.imprimir()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("&Edición"): menu_edicion(self),
            _("&Ver"): [
                *menu_zoom(self, self.tecla_zoom), None, menu_linea_braille(self, principal)],
            **propios,
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self.editor.voz.anunciar(principal.apariencia.cambiar_letra(pasos))),
        })

    def poner_apariencia(self, apariencia: Apariencia, _paleta: Paleta) -> None:
        """La llama el gestor de apariencia al preparar la ventana y en cada cambio."""
        self.editor.breves = apariencia.anuncios_breves

    def mostrar(self) -> None:
        """Muestra la ventana con el cursor en su sitio de inicio y anuncia los avisos."""
        self.Show()
        self.vista.poner_imagen(self._proceso.imagen, self._proceso.encaje)
        self.vista.poner_resultado(
            self._resultado.malla, self._resultado.conversion, self._proceso.encaje)
        self.editor.al_cambiar_resultado()
        self.vista.SetFocus()
        # Después del anuncio de posición que hace el editor al recibir el foco.
        wx.CallAfter(self._anunciar_inicio)

    def _anunciar_inicio(self) -> None:
        malla = self._resultado.malla
        fila, columna, sitio = self.inicio(malla)
        puntos = malla.contar()
        inicio = _("{que} {terminado}, {puntos}.").format(
            que=self._que.capitalize(), terminado=self.terminado,
            puntos=ngettext("{n} punto", "{n} puntos", puntos).format(n=puntos))
        self.editor.mover(fila, columna, aviso=" ".join(
            (inicio, *map(traducir, self._avisos), f"{sitio}. ")))

    def _al_editar(self, resultado: Resultado) -> None:
        self._resultado = resultado
        self.vista.poner_resultado(resultado.malla, resultado.conversion, self._proceso.encaje)

    # Proyecto.
    def _poner_titulo(self) -> None:
        proyecto = "" if self._ruta is None else f" - {self._ruta.name}"
        self.SetTitle(f"{self._que.capitalize()}: {self._dibujado}{proyecto} - ImaBraille")

    @property
    def nombre(self) -> str:
        """Nombre propuesto al guardar, exportar o imprimir."""
        return self._que if self._ruta is None else self._ruta.stem

    def _estado(self) -> EstadoDibujo:
        edicion = self._proceso.edicion
        return replace(
            self._inicial, borrados=edicion.borrados, anadidos=edicion.anadidos)

    def guardar(self, elegir: bool = False) -> bool:
        """Guarda el proyecto y pide la ruta si no la hay. True si quedó guardado."""
        ruta = self._ruta
        if ruta is None or elegir:
            ruta = elegir_ruta(self, _("Guardar proyecto"), TIPOS_PROYECTO, self.nombre + EXTENSION)
            if ruta is None:
                return False
        estado = self._estado()
        try:
            guardar_proyecto(estado, ruta)
        except OSError as error:
            mostrar_error(self, _("No se pudo guardar el proyecto"), error)
            return False
        self._ruta, self._guardado = ruta, estado
        self._poner_titulo()
        self.editor.voz.anunciar(_("Proyecto guardado en {archivo}.").format(archivo=ruta.name))
        return True

    # Salida.
    def _paginas(self) -> list[PaginaBraille]:
        """Páginas con los puntos editados; ninguna, tras avisar, si no se puede traducir."""
        try:
            with wx.BusyCursor():
                return self.componer(self._resultado.malla)
        except ErrorTraduccion as error:
            mostrar_error(self, _("No se puede traducir a braille"), error)
            return []

    def exportar(self) -> None:
        """Guarda las páginas de texto y el dibujo como trabajo Index, BRF o BRA."""
        paginas = self._paginas()
        if not paginas:
            return
        destino = self._principal.salida.exportar_paginas(
            self, _("Exportar {que}").format(que=self._que), self.nombre, paginas,
            self._proceso.pagina, FORMATOS_IMAGEN)
        if destino is not None:
            self.editor.voz.anunciar(_("Exportado a {archivo}. Páginas: {n}.").format(
                archivo=destino[0].name, n=destino[2]))

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta de las páginas, con los puntos editados."""
        paginas = self._paginas()
        mensaje = paginas and self._principal.salida.guardar_copia(
            self, self.nombre, paginas, self._proceso.pagina)
        if mensaje:
            self.editor.voz.anunciar(mensaje)

    def imprimir(self) -> None:
        """Imprime las páginas de texto y el dibujo con el diálogo común."""
        paginas = self._paginas()
        if paginas and self._principal.salida.imprimir_paginas(
            self, self.nombre, [paginas], self._proceso.pagina, list(self._avisos)
        ):
            self.editor.voz.anunciar(_("Trabajo enviado."))

    def confirmar_cambios(self) -> bool:
        """Ofrece guardar los cambios. False si el usuario cancela o no se pudo guardar."""
        if self._estado() == self._guardado:
            return True
        with wx.MessageDialog(
            self, _("{que}: hay cambios sin guardar. ¿Guardar el proyecto?").format(
                que=self._que.capitalize()),
            _("Cambios sin guardar"),
            wx.YES_NO | wx.CANCEL | wx.ICON_WARNING,
        ) as dialogo:
            dialogo.SetYesNoCancelLabels(_("&Guardar"), _("&No guardar"), _("&Cancelar"))
            respuesta = dialogo.ShowModal()
        return respuesta == wx.ID_NO or (respuesta == wx.ID_YES and self.guardar())

    def _al_cerrar(self, evento: wx.CloseEvent) -> None:
        if evento.CanVeto() and not self.confirmar_cambios():
            evento.Veto()
            return
        self.al_salir()
        self.Destroy()

    def al_salir(self) -> None:
        """Se llama justo antes de destruir la ventana."""
