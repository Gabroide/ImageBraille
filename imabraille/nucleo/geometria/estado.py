"""Estado de una figura: lo que se guarda en un proyecto y lo que se dibuja con ello."""

from dataclasses import dataclass

from imabraille.i18n import M_, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.funciones.definicion import ErrorDatos
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.operaciones import ErrorExpresion
from imabraille.nucleo.pagina import Pagina

from .definicion import DatosElemento, construir_elementos
from .exactos import ErrorGeometria, positivo
from .figura import Figura, FiguraTactil, dibujar_figura

ESCALA = "escala"  # campo de los errores de la escala
_MILIMETROS = M_("Milímetros por unidad")


@dataclass(frozen=True)
class DatosPlano:
    """Ejes y escala. A escala real, `mm_por_unidad` es lo que mide 1 unidad, como texto."""

    ejes: bool = False
    real: bool = False
    mm_por_unidad: str = "10"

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

    def __post_init__(self) -> None:
        self.figura()
        comprobar_puntos(self.borrados | self.anadidos, self.pagina)

    def figura(self) -> Figura:
        """La figura, sin dibujar."""
        return Figura(
            construir_elementos(self.elementos), self.plano.ejes, self.plano.leer_escala())


@dataclass(frozen=True)
class FiguraTerminada:
    """Estado y su dibujo, que no lleva los puntos editados a mano."""

    estado: EstadoFigura
    dibujo: FiguraTactil


def terminar_figura(estado: EstadoFigura) -> FiguraTerminada:
    """Dibuja la figura. Lanza `ErrorGeometria` si no cabe y `ErrorTraduccion` sin braille."""
    return FiguraTerminada(estado, dibujar_figura(estado.figura(), estado.pagina))
