"""Estado de una gráfica: lo que se guarda en un proyecto y lo que se calcula con ello."""

from collections.abc import Sequence
from dataclasses import dataclass

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.pagina import Pagina

from .definicion import DatosVentana
from .definicion_grafica import DatosFuncion, DatosRegion, construir_grafica, construir_regiones
from .estudio import estudiar
from .grafica import GraficaTactil, OpcionesGrafica, dibujar
from .resultados import Estudio


@dataclass(frozen=True)
class EstadoGrafica:
    """Todo lo que ha elegido el usuario. Dos estados iguales no tienen cambios.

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

    def __post_init__(self) -> None:
        construir_regiones(self.regiones, construir_grafica(self.funciones))
        self.ventana.construir(self.pagina)
        comprobar_puntos(self.borrados | self.anadidos, self.pagina)


@dataclass(frozen=True)
class GraficaTerminada:
    """Estado y lo calculado con él. `grafica` no lleva los puntos editados a mano."""

    estado: EstadoGrafica
    estudios: tuple[Estudio, ...]
    grafica: GraficaTactil


def terminar(
    estado: EstadoGrafica, estudios: Sequence[Estudio] | None = None
) -> GraficaTerminada:
    """Dibuja la gráfica. Sin `estudios`, los hace, y puede tardar. Lanza `ErrorVentana`."""
    modelo = construir_grafica(estado.funciones)
    if estudios is None:
        estudios = [estudiar(c.funcion) for c in modelo.curvas]
    grafica = dibujar(
        modelo, estudios, estado.ventana.construir(estado.pagina), estado.opciones,
        estado.pagina, construir_regiones(estado.regiones, modelo))
    return GraficaTerminada(estado, tuple(estudios), grafica)
