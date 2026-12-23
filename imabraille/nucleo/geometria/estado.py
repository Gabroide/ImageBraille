"""Estado de una figura: lo que se guarda en un proyecto y lo que se dibuja con ello."""

from dataclasses import dataclass

from imabraille.i18n import M_, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.funciones.definicion import GENERAL, DatosVentana, ErrorDatos
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.modelo import Ocultos
from imabraille.nucleo.funciones.operaciones import ErrorExpresion
from imabraille.nucleo.funciones.ventana import ErrorVentana, Ventana
from imabraille.nucleo.hojas.ajustes import AjustesHojas, pagina_del_dibujo
from imabraille.nucleo.pagina import Pagina

from .definicion import DatosElemento
from .exactos import ErrorGeometria, positivo
from .figura import Figura, FiguraTactil, dibujar_figura
from .ocultos import repartir

ESCALA = "escala"  # campo de los errores de la escala
_MILIMETROS = M_("Milímetros por unidad")


@dataclass(frozen=True)
class DatosPlano:
    """Ejes y escala. A escala real, `mm_por_unidad` es lo que mide 1 unidad, como texto.

    `ventana` es la parte del plano que se dibuja, si no es a escala real ni ajustada.
    """

    ejes: bool = False
    real: bool = False
    mm_por_unidad: str = "10"
    ventana: DatosVentana | None = None

    def leer_escala(self) -> float | None:
        """Milímetros por unidad, o None si se ajusta a la página. Lanza `ErrorDatos`."""
        if not self.real:
            return None
        try:
            return float(positivo(leer_numero(self.mm_por_unidad), _MILIMETROS))
        except ErrorExpresion as error:
            raise ErrorDatos({ESCALA: unir((_MILIMETROS, ": ", error, "."), "")}) from error
        except (ErrorGeometria, OverflowError) as error:
            raise ErrorDatos({ESCALA: unir((error, "."), "")}) from error


    def leer_ventana(self, pagina: Pagina) -> Ventana | None:
        """Lanza `ErrorDatos`."""
        if self.real or self.ventana is None:
            return None
        try:
            return self.ventana.construir(pagina)
        except ErrorVentana as error:
            raise ErrorDatos({GENERAL: unir((error, "."), "")}) from error


@dataclass(frozen=True)
class EstadoFigura:
    """Todo lo que ha elegido el usuario. Dos estados iguales no tienen cambios.

    Lanza `ErrorDatos` o `ErrorGeometria` si los elementos o la escala no son válidos.
    """

    elementos: tuple[DatosElemento, ...]
    plano: DatosPlano
    pagina: Pagina
    tabla: Tabla
    borrados: frozenset[tuple[int, int]] = frozenset()
    anadidos: frozenset[tuple[int, int]] = frozenset()
    hojas: AjustesHojas | None = None  # si se reparte en varias

    def __post_init__(self) -> None:
        self.figura()
        comprobar_puntos(
            self.borrados | self.anadidos, pagina_del_dibujo(self.pagina, self.hojas))

    def figura(self, ocultos: Ocultos = Ocultos.IGUAL) -> Figura:
        """La figura, sin dibujar."""
        dibujados, tapados = repartir(self.elementos, ocultos)
        return Figura(
            dibujados, self.plano.ejes, self.plano.leer_escala(),
            self.plano.leer_ventana(pagina_del_dibujo(self.pagina, self.hojas)), tapados)


@dataclass(frozen=True)
class FiguraTerminada:
    """Estado y su dibujo, que no lleva los puntos editados a mano."""

    estado: EstadoFigura
    dibujo: FiguraTactil


def terminar_figura(
    estado: EstadoFigura, ocultos: Ocultos = Ocultos.IGUAL
) -> FiguraTerminada:
    """Dibuja la figura. Lanza `ErrorGeometria` si no cabe y `ErrorTraduccion` sin braille."""
    return FiguraTerminada(estado, dibujar_figura(
        estado.figura(ocultos), pagina_del_dibujo(estado.pagina, estado.hojas)))
