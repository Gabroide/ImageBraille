"""Ventana de una gráfica terminada: exploración, sonido y exportación en tinta."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.graficas.exploracion import Exploracion
from imabraille.gui.graficas.sonido_grafica import SonidoGrafica
from imabraille.gui.sonido import reproductor
from imabraille.gui.ventana_dibujo import VentanaDibujo
from imabraille.i18n import _, interfaz
from imabraille.nucleo.braille.tablas import contenido_de
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.funciones.definicion import texto_escala
from imabraille.nucleo.funciones.descripcion import enumerar
from imabraille.nucleo.funciones.estado import EstadoGrafica, GraficaTerminada, terminar
from imabraille.nucleo.funciones.formula import expresion_escrita
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.funciones.tinta import dibujar_tinta
from imabraille.nucleo.geometria.informe import redactar_encima
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.serializacion import escribir_seguro

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_TIPOS_PNG = _("Imagen PNG (*.png)|*.png")


class VentanaGrafica(VentanaDibujo):
    """`ruta` es la del proyecto del que se ha abierto, o None si la gráfica es nueva."""

    tecla_zoom = "Ctrl+"  # F8 es de la exploración; F9 y Mayús+F9, del sonido

    def __init__(
        self, principal: "Ventana", terminada: GraficaTerminada, ruta: Path | None = None
    ) -> None:
        grafica, modelo = terminada.grafica, terminada.grafica.modelo
        tramos = modelo.curvas[0].funcion.tramos
        nombre = _("función a trozos")
        if modelo.varias:
            nombre = _("funciones {claves}").format(
                claves=enumerar([c.clave for c in modelo.curvas], interfaz()))
        elif len(tramos) == 1:
            nombre = expresion_escrita(tramos[0].expresion, principal.formulas, interfaz())
        super().__init__(
            principal, _("gráfica"), nombre, terminada.estado, grafica.malla, grafica.origen,
            grafica.avisos, ruta)
        self._terminada = terminada
        self.SetStatusText(texto_escala(grafica.escala, principal.formulas, interfaz()), 1)
        self.exploracion = Exploracion(self, self.editor, terminada, principal.formulas)
        self.sonido = SonidoGrafica(self, terminada, principal.apariencia)
        casillas = self.poner_barra(
            {_("E&xplorar"): self.exploracion.menu(), _("&Sonido"): self.sonido.menu()},
            [(wx.ID_ANY, _("Exportar en &tinta (PNG)…"), lambda _e: self.exportar_tinta())])
        self.exploracion.poner_casillas(casillas)
        principal.apariencia.preparar(self)

    @property
    def terminada(self) -> GraficaTerminada:
        """La gráfica como se dibujó, sin los puntos editados."""
        return self._terminada

    def inicio(self, malla: MallaPuntos) -> tuple[int, int, str]:
        escala = self._terminada.grafica.escala
        cruce = escala.a_punto(escala.x_del_eje_y, escala.y_del_eje_x, malla)
        return *cruce, _("Cruce de los ejes")

    def rehacer(self, estado: EstadoGrafica) -> "VentanaGrafica":
        return VentanaGrafica(
            self._principal, terminar(estado, self._terminada.estudios), self._ruta)

    def componer(self, malla: MallaPuntos) -> list[PaginaBraille]:
        t = self._terminada
        grafica = replace(t.grafica, malla=malla)
        geometria = () if t.encima is None else redactar_encima(
            t.encima, contenido_de(t.estado.tabla))
        return componer(
            t.estudios, grafica, t.estado.opciones, t.estado.tabla, geometria=geometria)

    def exportar_tinta(self) -> None:
        """Guarda la gráfica en tinta, que no lleva los puntos editados a mano."""
        ruta = elegir_ruta(self, _("Exportar en tinta"), _TIPOS_PNG, f"{self.nombre}.png")
        if ruta is None:
            return
        try:
            escribir_seguro(ruta, dibujar_tinta(
                self._terminada.grafica, encima=self._terminada.encima))
        except (OSError, ValueError) as error:
            mostrar_error(self, _("No se pudo exportar"), error)
            return
        self.editor.voz.anunciar(_("Exportado a {archivo}.").format(archivo=ruta.name))

    def al_salir(self) -> None:
        reproductor.parar()
