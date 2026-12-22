"""Ventana de un dibujo calculado: editor de puntos, guardar, imprimir y exportar."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import wx

from imabraille.gui.dialogo_hojas import elegir_hojas
from imabraille.gui.dialogos_archivo import TIPOS_PROYECTO, elegir_ruta, mostrar_error
from imabraille.gui.editor import Editor
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.hojas import division_de, texto_reparto
from imabraille.gui.menus import (
    Elemento, menu_accesibilidad, menu_edicion, menu_hojas, menu_linea_braille,
    menu_microcapsulado, menu_revision, menu_zoom, poner_menus,
)
from imabraille.gui.microcapsulado import exportar_dibujo
from imabraille.gui.revision import Revisor
from imabraille.gui.teclas import cambiar_panel
from imabraille.gui.vista import Vista
from imabraille.i18n import _, ngettext, traducir
from imabraille.impresion.exportadores import FORMATOS_IMAGEN
from imabraille.nucleo.apariencia import Apariencia, Paleta
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.hojas.ajustes import tamano_util
from imabraille.nucleo.hojas.montaje import montar_paginas
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.proceso import Proceso, Resultado
from imabraille.nucleo.proyecto import EXTENSION, EstadoDibujo, guardar_proyecto

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_PX_POR_MM = 4


class VentanaDibujo(wx.Frame):
    """Base de las ventanas de gráficas, figuras y gráficos estadísticos.

    Usa la apariencia y la impresora de la ventana principal. `que` es «gráfica», «figura»…;
    `titulo`, lo que dibuja; `origen`, de qué es cada punto de la malla; `ruta`, la del proyecto
    del que se ha abierto, o None si es nueva.
    """

    tecla_zoom = ""  # delante de las de función del zoom, si la ventana las usa para otra cosa
    terminado = _("terminada")  # cómo se anuncia al mostrarla

    def __init__(
        self, principal: "Ventana", que: str, titulo: str, estado: EstadoDibujo,
        malla: MallaPuntos, origen: MapaOrigen, avisos: Sequence[str], ruta: Path | None,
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
        self._resultado = Resultado(
            [], [], Conversion(malla, {}, ()), edicion.aplicar(malla), origen=origen)
        self.CreateStatusBar(2)
        self.SetStatusWidths([-2, -3])
        self.vista = Vista(self)
        self.vista.ver_imagen = False
        self.editor = Editor(
            self.vista, lambda: (self._proceso, self._resultado), self._al_editar,
            self.SetStatusText)
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(self.vista, 1, wx.EXPAND)
        self.revision = Revisor(self, self.editor, principal)
        disposicion.Add(self.revision.panel, 0, wx.EXPAND | wx.ALL, 4)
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

    def rehacer(self, estado: EstadoDibujo) -> "VentanaDibujo":
        """Otra ventana con el estado dibujado. Lanza `ValueError` o `ErrorTraduccion`."""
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
                menu_microcapsulado(lambda: exportar_dibujo(self, principal)), *exportar,
                None,
                (wx.ID_PRINT, _("&Imprimir…\tCtrl+P"), lambda _e: self.imprimir()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("&Edición"): menu_edicion(self),
            _("&Ver"): [
                *menu_zoom(self, self.tecla_zoom), None, menu_linea_braille(self, principal), None,
                *menu_revision(self), None, *menu_hojas(self), None,
                (wx.ID_ANY, _("Cambiar entre el dib&ujo y la revisión\tF6"),
                 lambda _e: self.SetStatusText(
                     cambiar_panel((self.vista, self.revision.panel), 1).GetName()))],
            **propios,
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self.editor.voz.anunciar(principal.apariencia.cambiar_letra(pasos))),
        })

    def poner_apariencia(self, apariencia: Apariencia, _paleta: Paleta) -> None:
        """La llama el gestor de apariencia al preparar la ventana y en cada cambio."""
        self.editor.breves = apariencia.anuncios_breves

    def mostrar(self, aviso: str = "") -> None:
        """Muestra la ventana con el cursor en su sitio de inicio y anuncia los avisos."""
        self.Show()
        self.vista.poner_imagen(self._proceso.imagen, self._proceso.encaje)
        self._al_editar(self._resultado)
        self.editor.al_cambiar_resultado()
        self.vista.SetFocus()
        # Después del anuncio de posición que hace el editor al recibir el foco.
        wx.CallAfter(self._anunciar_inicio, aviso)

    def _anunciar_inicio(self, aviso: str) -> None:
        malla = self._resultado.malla
        fila, columna, sitio = self.inicio(malla)
        puntos = malla.contar()
        inicio = _("{que} {terminado}, {puntos}.").format(
            que=self._que.capitalize(), terminado=self.terminado,
            puntos=ngettext("{n} punto", "{n} puntos", puntos).format(n=puntos))
        self.editor.mover(fila, columna, aviso=" ".join(
            (inicio, *filter(None, [aviso]), *map(traducir, self._avisos), f"{sitio}. ")))

    def _al_editar(self, resultado: Resultado) -> None:
        self._resultado = resultado
        self.vista.poner_resultado(
            resultado.malla, resultado.conversion, self._proceso.encaje,
            division_de(self._proceso, resultado))
        self.revision.pedir(resultado)

    def repartir(self) -> None:
        """Pide cómo repartir el dibujo en hojas y lo dibuja otra vez, en otra ventana si hace falta."""
        estado = self._inicial
        eleccion = elegir_hojas(
            self, self._principal.apariencia, estado.hojas, tamano_util(estado.pagina),
            estado.pagina, self._proceso.edicion)
        if eleccion is None:
            return
        hojas, cambia = eleccion
        aviso = texto_reparto(hojas, estado.pagina)
        if not cambia:
            self._inicial = replace(estado, hojas=hojas)
            self.vista.SetFocus()
            wx.CallAfter(self.editor.voz.anunciar, aviso)
            return
        try:
            with wx.BusyCursor():
                nueva = self.rehacer(replace(
                    estado, hojas=hojas, borrados=frozenset(), anadidos=frozenset()))
        except (ErrorTraduccion, ValueError) as error:
            mostrar_error(self, _("No se puede repartir así"), error)
            return
        nueva._guardado = self._guardado
        nueva.mostrar(aviso)
        self._descartar()

    # Proyecto.
    def _poner_titulo(self) -> None:
        proyecto = "" if self._ruta is None else f" - {self._ruta.name}"
        self.SetTitle(f"{self._que.capitalize()}: {self._dibujado}{proyecto} - ImaBraille")

    @property
    def nombre(self) -> str:
        """Nombre propuesto al guardar, exportar o imprimir."""
        return self._que if self._ruta is None else self._ruta.stem

    def estado(self) -> EstadoDibujo:
        """El del proyecto, con los puntos editados."""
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
        estado = self.estado()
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
    def paginas(self) -> tuple[list[PaginaBraille], tuple[str, ...]]:
        """Páginas con los puntos editados, ya repartidas en hojas, y avisos del reparto.

        Ninguna, tras avisar, si no se puede traducir.
        """
        try:
            with wx.BusyCursor():
                paginas = self.componer(self._resultado.malla)
                if self._inicial.hojas is None:
                    return paginas, ()
                return montar_paginas(paginas, self._inicial.hojas.opciones, self._inicial.tabla)
        except ErrorTraduccion as error:
            mostrar_error(self, _("No se puede traducir a braille"), error)
            return [], ()

    def exportar(self) -> None:
        """Guarda las páginas de texto y el dibujo como trabajo Index, BRF o BRA."""
        paginas, avisos = self.paginas()
        if not paginas:
            return
        destino = self._principal.salida.exportar_paginas(
            self, _("Exportar {que}").format(que=self._que), self.nombre, paginas,
            self._inicial.pagina, FORMATOS_IMAGEN, self.revision.ir_al_primero)
        if destino is not None:
            self.editor.voz.anunciar(" ".join((_("Exportado a {archivo}. Páginas: {n}.").format(
                archivo=destino[0].name, n=destino[2]), *map(traducir, avisos))))

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta de las páginas, con los puntos editados."""
        paginas, _avisos = self.paginas()
        mensaje = paginas and self._principal.salida.guardar_copia(
            self, self.nombre, paginas, self._inicial.pagina)
        if mensaje:
            self.editor.voz.anunciar(mensaje)

    def imprimir(self) -> None:
        """Imprime las páginas de texto y el dibujo con el diálogo común."""
        paginas, avisos = self.paginas()
        if paginas and self._principal.salida.imprimir_paginas(
            self, self.nombre, [paginas], self._inicial.pagina, [*self._avisos, *avisos],
            self._principal.salida.legibilidad(paginas), self.revision.ir_al_primero
        ):
            self.editor.voz.anunciar(_("Trabajo enviado."))

    def confirmar_cambios(self) -> bool:
        """Ofrece guardar los cambios. False si el usuario cancela o no se pudo guardar."""
        if self.estado() == self._guardado:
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
        self._descartar()

    def _descartar(self) -> None:
        self.revision.cancelar()
        self.al_salir()
        self.Destroy()

    def al_salir(self) -> None:
        """Se llama justo antes de destruir la ventana."""
