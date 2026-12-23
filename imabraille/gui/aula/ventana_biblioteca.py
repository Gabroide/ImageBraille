"""Ventana de la biblioteca del centro: buscar trabajos y abrirlos, imprimirlos o compartirlos."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.apertura import abrir_contenido, usar_en_ficha
from imabraille.gui.aula.controles import boton
from imabraille.gui.aula.panel_busqueda import PanelBusqueda
from imabraille.gui.aula.preferencias_biblioteca import pedir_almacen
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.menus import menu_accesibilidad, poner_menus
from imabraille.i18n import _, ngettext, traducir
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.contenido import paginas_de, papel_de
from imabraille.nucleo.biblioteca.entrada import Entrada, ErrorBiblioteca
from imabraille.nucleo.biblioteca.filas import preguntar_borrado
from imabraille.nucleo.biblioteca.paquetes import EXTENSION, exportar, importar
from imabraille.nucleo.biblioteca.propuesta import autor_de
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.fichas.generacion import avisos_de, limpiar_nombre

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

TIPOS_PAQUETE = _("Paquete de la biblioteca ({patron})|{patron}").format(patron=f"*{EXTENSION}")


def abrir_biblioteca(principal: "Ventana") -> None:
    """Muestra la ventana o vuelve a la que ya está abierta."""
    for ventana in principal.GetChildren():
        if isinstance(ventana, VentanaBiblioteca):
            ventana.Iconize(False)
            ventana.Raise()
            return
    almacen = pedir_almacen(principal, principal)
    if almacen is not None:
        VentanaBiblioteca(principal, almacen).Show()


class VentanaBiblioteca(wx.Frame):
    """Entrar abre una copia y Supr borra. Usa la impresora de la ventana principal."""

    def __init__(self, principal: "Ventana", almacen: Almacen) -> None:
        titulo = (
            _("Biblioteca de solo lectura: {carpeta} - ImaBraille") if almacen.solo_lectura
            else _("Biblioteca: {carpeta} - ImaBraille"))
        super().__init__(
            principal, title=titulo.format(carpeta=almacen.carpeta), size=(960, 780))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal, self._almacen = principal, almacen
        poner_menus(self, {
            _("&Archivo"): [
                (wx.ID_REFRESH, _("Ac&tualizar la lista\tF5"),
                 lambda _e: self.panel.actualizar()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self.panel.avisar(principal.apariencia.cambiar_letra(pasos))),
        })
        fondo = wx.Panel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.panel = PanelBusqueda(fondo, almacen, self.abrir_copia, self.borrar)
        caja.Add(self.panel, 1, wx.EXPAND | wx.ALL, 4)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        for texto, accion, escribe in (
            (_("Abrir co&pia"), self.abrir_copia, False),
            (_("Usar en &ficha…"), self.usar, False),
            (_("&Imprimir…"), self.imprimir, False),
            (_("Duplicar &y editar"), self.editar, False),
            (_("B&orrar…"), self.borrar, True),
            (_("E&xportar paquete…"), self.exportar, False),
            (_("I&mportar paquete…"), self.importar, True),
        ):
            boton(fondo, botones, texto, accion).Enable(not (escribe and almacen.solo_lectura))
        caja.Add(botones, 0, wx.EXPAND)
        fondo.SetSizer(caja)
        principal.apariencia.preparar(self)
        self.panel.texto.SetFocus()

    def _con_elegida(self, titulo: str, accion: Callable[[Entrada], None]) -> None:
        """Hace algo con la entrada elegida y explica por qué no se puede, si falla."""
        entrada = self.panel.elegida
        if entrada is None:
            self.panel.avisar(_("No hay ningún trabajo elegido."))
            return
        try:
            accion(entrada)
        except (ErrorTraduccion, ValueError) as error:
            mostrar_error(self, titulo, error)

    # Usar.
    def abrir_copia(self) -> None:
        """Abre una copia, que no tiene nada que ver con la entrada."""
        self._con_elegida(
            _("No se puede abrir la copia"),
            lambda e: abrir_contenido(self._principal, self._almacen.abrir(e)))

    def editar(self) -> None:
        """Abre una copia que, al guardarla en la biblioteca, será la versión siguiente."""
        self._con_elegida(
            _("No se puede abrir la copia"),
            lambda e: abrir_contenido(self._principal, self._almacen.abrir(e), e))

    def usar(self) -> None:
        """Pone el proyecto como material de un ejercicio."""
        self._con_elegida(
            _("No se puede usar en una ficha"),
            lambda e: usar_en_ficha(self, self._principal, self._almacen.material(e)))

    def imprimir(self) -> None:
        """Imprime el trabajo sin abrirlo."""
        self._con_elegida(_("No se puede imprimir"), self._imprimir)

    def _imprimir(self, entrada: Entrada) -> None:
        with wx.BusyCursor():
            contenido = self._almacen.abrir(entrada)
            paginas = paginas_de(contenido, entrada.datos.tabla)
        salida = self._principal.salida
        if salida.imprimir_paginas(
            self, limpiar_nombre(entrada.datos.titulo), [paginas], papel_de(contenido),
            [*avisos_de(paginas)], salida.legibilidad(paginas)
        ):
            self.panel.avisar(_("Trabajo enviado."))

    # Cambiar la biblioteca.
    def borrar(self) -> None:
        """Lleva la entrada a la papelera, tras confirmarlo."""
        self._con_elegida(_("No se puede borrar"), self._borrar)

    def _borrar(self, entrada: Entrada) -> None:
        self._almacen.exigir_escritura()
        autor = autor_de(self._principal.archivo.biblioteca.autor)
        if wx.MessageBox(
            traducir(preguntar_borrado(entrada, autor)), _("Borrar de la biblioteca"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) != wx.YES:
            return
        with wx.BusyCursor():
            self._almacen.borrar(entrada)
        self.panel.avisar(_("Borrado: «{titulo}».").format(titulo=entrada.datos.titulo))
        self.panel.lista.control.SetFocus()
        self.panel.actualizar()

    # Paquetes.
    def exportar(self) -> None:
        """Guarda en un paquete el trabajo elegido o todos los que se han encontrado."""
        self._con_elegida(_("No se puede exportar el paquete"), self._exportar)

    def _exportar(self, entrada: Entrada) -> None:
        entradas = (entrada,)
        encontradas = self.panel.entradas
        if len(encontradas) > 1:
            with wx.SingleChoiceDialog(
                self, _("¿Qué lleva el paquete?"), _("Exportar paquete"),
                [_("Solo «{titulo}»").format(titulo=entrada.datos.titulo),
                 _("Los {n} resultados de la búsqueda").format(n=len(encontradas))],
            ) as dialogo:
                if dialogo.ShowModal() != wx.ID_OK:
                    return
                if dialogo.GetSelection() == 1:
                    entradas = encontradas
        nombre = limpiar_nombre(entrada.datos.titulo) if len(entradas) == 1 else _("biblioteca")
        ruta = elegir_ruta(self, _("Exportar paquete"), TIPOS_PAQUETE, nombre + EXTENSION)
        if ruta is None:
            return
        with wx.BusyCursor():
            exportar(self._almacen, entradas, ruta)
        self.panel.avisar(ngettext(
            "Exportado {n} trabajo a {archivo}.", "Exportados {n} trabajos a {archivo}.",
            len(entradas)).format(n=len(entradas), archivo=ruta.name))

    def importar(self) -> None:
        """Añade a la biblioteca los trabajos de un paquete de otro centro."""
        ruta = elegir_ruta(self, _("Importar paquete"), TIPOS_PAQUETE)
        if ruta is None:
            return
        try:
            with wx.BusyCursor():
                hecho = importar(self._almacen, ruta)
        except ErrorBiblioteca as error:
            mostrar_error(self, _("No se puede importar el paquete"), error)
            return
        wx.MessageBox(
            traducir(hecho.resumen()), _("Importar paquete"), wx.OK | wx.ICON_INFORMATION, self)
        self.panel.actualizar()
