"""Estado de una gráfica: lo que se guarda en un proyecto y lo que se calcula con ello."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.geometria.definicion import DatosElemento, construir_elementos
from imabraille.nucleo.geometria.figura import Figura, FiguraTactil, dibujar_encima
from imabraille.nucleo.hojas.ajustes import AjustesHojas, pagina_del_dibujo
from imabraille.nucleo.legibilidad.origen import combinar
from imabraille.nucleo.pagina import Pagina

from .definicion import DatosVentana
from .definicion_grafica import DatosFuncion, DatosRegion, construir_grafica, construir_regiones
from .estudio import estudiar
from .grafica import GraficaTactil, OpcionesGrafica, dibujar
from .resultados import Estudio


@dataclass(frozen=True)
class EstadoGrafica:
    """Todo lo que ha elegido el usuario. Dos estados iguales no tienen cambios.

    `elementos` son los de geometría que se dibujan en los mismos ejes.

    Lanza `ErrorDatos` o `ErrorVentana` si las funciones, las regiones o la ventana no son válidas.
    """

    funciones: tuple[DatosFuncion, ...]
    regiones: tuple[DatosRegion, ...]
    pagina: Pagina
    ventana: DatosVentana
    opciones: OpcionesGrafica
    tabla: Tabla
    borrados: frozenset[tuple[int, int]] = frozenset()
    anadidos: frozenset[tuple[int, int]] = frozenset()
    elementos: tuple[DatosElemento, ...] = ()
    hojas: AjustesHojas | None = None  # si se reparte en varias

    def __post_init__(self) -> None:
        construir_regiones(self.regiones, construir_grafica(self.funciones))
        pagina = pagina_del_dibujo(self.pagina, self.hojas)
        self.ventana.construir(pagina)
        construir_elementos(self.elementos)
        comprobar_puntos(self.borrados | self.anadidos, pagina)


@dataclass(frozen=True)
class GraficaTerminada:
    """Estado y lo calculado con él. `grafica` no lleva los puntos editados a mano.

    `encima` es la geometría, si la hay; `grafica` ya la incluye en su malla y en sus avisos.
    """

    estado: EstadoGrafica
    estudios: tuple[Estudio, ...]
    grafica: GraficaTactil
    encima: FiguraTactil | None = None


def terminar(
    estado: EstadoGrafica, estudios: Sequence[Estudio] | None = None
) -> GraficaTerminada:
    """Dibuja la gráfica. Sin `estudios`, los hace, y puede tardar. Lanza `ErrorVentana`.

    Con geometría, también `ErrorTraduccion` si no hay braille para sus claves.
    """
    modelo = construir_grafica(estado.funciones)
    pagina = pagina_del_dibujo(estado.pagina, estado.hojas)
    if estudios is None:
        estudios = [estudiar(c.funcion) for c in modelo.curvas]
    grafica = dibujar(
        modelo, estudios, estado.ventana.construir(pagina), estado.opciones,
        pagina, construir_regiones(estado.regiones, modelo))
    if not estado.elementos:
        return GraficaTerminada(estado, tuple(estudios), grafica)
    figura = Figura(construir_elementos(estado.elementos), ejes=True)
    curvas = {M_("la curva"): [
        punto for trozo in grafica.curva for punto in recorrido_de_mm(trozo, grafica.malla)]}
    usadas = len(modelo.curvas) if modelo.varias else 0
    encima = dibujar_encima(figura, grafica.escala, grafica.malla, curvas, usadas)
    grafica = replace(
        grafica, malla=encima.malla, avisos=(*grafica.avisos, *encima.avisos),
        origen=combinar(encima.malla, grafica.origen, encima.origen))
    return GraficaTerminada(estado, tuple(estudios), grafica, encima)
