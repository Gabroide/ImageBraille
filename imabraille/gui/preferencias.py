"""Opciones que se recuerdan de una vez para otra."""

from typing import TYPE_CHECKING

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.sonido import reproductor
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.ocho_puntos import CELDAS_PREDETERMINADAS
from imabraille.nucleo.braille.tablas import elegir_contenidos
from imabraille.nucleo.configuracion import (
    Configuracion, OpcionesBiblioteca, OpcionesIdioma, OpcionesRegistro,
    cargar_configuracion, guardar_configuracion, ruta_configuracion,
)

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class Preferencias:
    """Las que no están en los controles de la ventana, y cómo se leen y se guardan todas."""

    def __init__(self, ventana: "Ventana") -> None:
        self._ventana = ventana
        self.celdas_linea = CELDAS_PREDETERMINADAS  # de la línea braille del usuario
        self.idiomas = OpcionesIdioma()
        self.biblioteca = OpcionesBiblioteca()
        self.registro = OpcionesRegistro()

    def cargar_configuracion(self) -> None:
        """Pone en la ventana las últimas opciones usadas."""
        configuracion = cargar_configuracion(ruta_configuracion())
        self._ventana.salida.opciones = configuracion.impresion
        self._ventana.salida.tinta = configuracion.tinta
        self._ventana.salida.microcapsulado = configuracion.microcapsulado
        self._ventana.salida.poner_perfil(configuracion.perfil)
        self._ventana.apariencia.poner(configuracion.apariencia)
        self._ventana.formulas = configuracion.formulas
        self._ventana.rotulos.poner_opciones(configuracion.rotulos)
        reproductor.opciones = configuracion.sonido
        self.celdas_linea = configuracion.celdas_linea
        self.idiomas = configuracion.idiomas
        self.biblioteca = configuracion.biblioteca
        self.registro = configuracion.registro
        elegir_contenidos(self.idiomas.contenidos)
        try:
            self._ventana.poner_opciones(
                configuracion.pagina, configuracion.preproceso, configuracion.filtro)
        except ValueError as error:
            self._ventana.estado(_("No se recuperan las últimas opciones: {error}").format(
                error=traducir(error)))

    def guardar_configuracion(self) -> None:
        """Recuerda las opciones actuales y la última impresora."""
        opciones = self._ventana.opciones
        try:
            configuracion = Configuracion(
                opciones.pagina(), opciones.preproceso(), opciones.filtro(), self._ventana.salida.opciones,
                self._ventana.apariencia.actual, self._ventana.formulas, self._ventana.rotulos.opciones(),
                reproductor.opciones, self.celdas_linea, self._ventana.salida.tinta,
                self.idiomas, self._ventana.salida.perfil, self._ventana.salida.microcapsulado,
                self.biblioteca, self.registro)
            guardar_configuracion(configuracion, ruta_configuracion())
        except (OSError, ValueError) as error:
            mostrar_error(self._ventana, _("No se pueden recordar las opciones"), error)
