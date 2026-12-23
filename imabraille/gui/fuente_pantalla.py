"""Lo que una ventana enseña en la pantalla táctil: su dibujo, su cursor y su recorrido."""

from typing import TYPE_CHECKING

from imabraille.gui.graficas.ventana_grafica import VentanaGrafica
from imabraille.gui.ventana_dibujo import VentanaDibujo
from imabraille.nucleo.braille.tablas import Tabla, tabla_de_idioma
from imabraille.nucleo.documento_braille import Bloque, PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pantallas.origenes import (
    Origen, OrigenDibujo, OrigenGrafica, a_usuario,
)
from imabraille.nucleo.pantallas.sesion import Lugar
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class FuentePantalla:
    """La ventana principal o la de un dibujo. Los lugares van en la unidad de su origen."""

    def __init__(self, ventana: "Ventana | VentanaDibujo") -> None:
        self.ventana, self.vista = ventana, ventana.editor.vista
        self._grafica: OrigenGrafica | None = None
        if isinstance(ventana, VentanaGrafica):
            self._grafica = OrigenGrafica(ventana.terminada)

    @property
    def nombre(self) -> str:
        """El propuesto al exportar."""
        if isinstance(self.ventana, VentanaDibujo):
            return self.ventana.nombre
        return self.ventana.archivo.nombre_salida

    @property
    def tabla(self) -> Tabla:
        if isinstance(self.ventana, VentanaDibujo):
            return self.ventana.estado().tabla
        return tabla_de_idioma(self.ventana.rotulos.opciones().idioma)

    @property
    def al_dia(self) -> bool:
        """Si no se está calculando otra cosa."""
        return isinstance(self.ventana, VentanaDibujo) or self.ventana.al_dia

    @property
    def oculta_edicion(self) -> bool:
        """Si hay puntos editados a mano que no se ven en la pantalla."""
        if self._grafica is None:
            return False
        estado = self.ventana.estado()
        return bool(estado.borrados or estado.anadidos)

    def origen(self) -> Origen | None:
        """El dibujo actual, o None si no hay. El de una gráfica es siempre el mismo."""
        resultado = self.ventana.editor.resultado
        if self.vista.malla is None or resultado is None:
            return None
        return self._grafica or OrigenDibujo(
            PaginaGrafica(resultado.malla, origen=resultado.origen), self.tabla)

    def cursor(self) -> Lugar | None:
        """El punto del recorrido de la gráfica o, si no se está recorriendo, el del cursor."""
        if self.vista.malla is None or self.vista.cursor is None:
            return None
        mm = self.vista.malla.punto_a_mm(*self.vista.cursor)
        if self._grafica is None:
            return mm
        return self.recorrido() or a_usuario(self.ventana.terminada.grafica.escala, *mm)

    def recorrido(self) -> Lugar | None:
        """El punto de la curva que se está explorando."""
        if self._grafica is None or not self.ventana.exploracion.activa:
            return None
        return self.ventana.exploracion.recorrido.punto

    def partes(self, visible: MallaPuntos) -> list[Bloque | MallaPuntos]:
        """Textos y dibujo en su orden, con lo que se ve en lugar del dibujo.

        Lanza `ErrorTraduccion`.
        """
        partes: list[Bloque | MallaPuntos] = []
        vistos: set[int] = set()
        for pagina in self._paginas():
            if isinstance(pagina, PaginaGrafica):
                partes.append(visible)
            elif isinstance(pagina, PaginaTexto) and id(pagina.bloques) not in vistos:
                vistos.add(id(pagina.bloques))  # las páginas de un mismo texto lo comparten
                partes += pagina.bloques
        return partes

    def _paginas(self) -> list[PaginaBraille]:
        """Sin repartir en hojas."""
        resultado = self.ventana.editor.resultado
        if isinstance(self.ventana, VentanaDibujo):
            return self.ventana.componer(resultado.malla)
        return paginas_con_leyenda(
            resultado.malla, self.ventana.proceso.rotulos, f"Leyenda de {self.nombre}",
            self.tabla, resultado.texturas.regiones)
