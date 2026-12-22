"""Estado de un gráfico estadístico: lo que se guarda en un proyecto y lo que se dibuja con ello."""

from dataclasses import dataclass, replace
from enum import Enum

from imabraille.i18n import M_, N_, unir
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.operaciones import ErrorExpresion
from imabraille.nucleo.hojas.ajustes import AjustesHojas, pagina_del_dibujo
from imabraille.nucleo.pagina import Pagina

from .datos import Datos, ErrorEstadistica
from .entrada import DatosEscritos
from .graficos import GraficoTactil, OpcionesGrafico, TipoGrafico, dibujar_grafico
from .textos import texto

INTERVALOS = "intervalos"  # campo de los errores de los intervalos


class ModoIntervalos(Enum):
    """Cómo se eligen los intervalos del histograma, con su nombre para el usuario."""

    AUTOMATICOS = N_("automáticos")
    NUMERO = N_("por su número")
    ANCHO = N_("por su ancho")


@dataclass(frozen=True)
class DatosGrafico:
    """Tipo y opciones del gráfico. `intervalos` es el número o el ancho, como texto.

    `series` son las posiciones de las que se dibujan; vacía, todas.
    """

    tipo: TipoGrafico = TipoGrafico.BARRAS
    series: tuple[int, ...] = ()
    modo_intervalos: ModoIntervalos = ModoIntervalos.AUTOMATICOS
    intervalos: str = ""
    agrupar_otros: bool = False

    def leer_opciones(self) -> OpcionesGrafico:
        """Lanza `ErrorDatos` si el número o el ancho de los intervalos no vale."""
        opciones = OpcionesGrafico(self.tipo, agrupar_otros=self.agrupar_otros)
        if self.tipo is not TipoGrafico.HISTOGRAMA or (
            self.modo_intervalos is ModoIntervalos.AUTOMATICOS
        ):
            return opciones
        try:
            numero = leer_numero(self.intervalos)
            if not numero > 0:
                raise ErrorDatos({INTERVALOS: M_("Debe ser mayor que 0.")})
            if self.modo_intervalos is ModoIntervalos.ANCHO:
                return replace(opciones, ancho_intervalo=float(numero))
        except ErrorExpresion as error:
            raise ErrorDatos({INTERVALOS: unir((error, "."), "")}) from error
        except (TypeError, OverflowError) as error:
            raise ErrorDatos({INTERVALOS: M_("No es un número válido.")}) from error
        if not numero.is_Integer:
            raise ErrorDatos({INTERVALOS: M_("Debe ser un número entero.")})
        return replace(opciones, intervalos=int(numero))


@dataclass(frozen=True)
class EstadoEstadistica:
    """Todo lo que ha elegido el usuario. Dos estados iguales no tienen cambios.

    Lanza `ErrorDatos` si los datos o las opciones no son válidos.
    """

    escritos: DatosEscritos
    grafico: DatosGrafico
    con_tabla: bool
    pagina: Pagina
    tabla: Tabla
    borrados: frozenset[tuple[int, int]] = frozenset()
    anadidos: frozenset[tuple[int, int]] = frozenset()
    hojas: AjustesHojas | None = None  # si se reparte en varias

    def __post_init__(self) -> None:
        self.datos()
        self.grafico.leer_opciones()
        comprobar_puntos(
            self.borrados | self.anadidos, pagina_del_dibujo(self.pagina, self.hojas))

    def datos(self) -> Datos:
        """Los datos con las series elegidas. Las que no tienen nombre conservan su número."""
        datos, elegidas = self.escritos.leer(), self.grafico.series
        if not elegidas:
            return datos
        if list(elegidas) != sorted(set(elegidas) & set(range(len(datos.series)))):
            raise ErrorDatos({GENERAL: M_("Alguna de las series elegidas no existe.")})
        series = [
            replace(s, nombre=s.nombre or texto("serie", contenido_de(self.tabla), n=i))
            for i, s in enumerate(datos.series, 1)]
        return replace(datos, series=tuple(series[i] for i in elegidas))


@dataclass(frozen=True)
class GraficoTerminado:
    """Estado y su dibujo, que no lleva los puntos editados a mano."""

    estado: EstadoEstadistica
    dibujo: GraficoTactil


def terminar_grafico(estado: EstadoEstadistica) -> GraficoTerminado:
    """Dibuja el gráfico. Lanza `ErrorDatos` si no se puede con esos datos en esa página."""
    try:
        dibujo = dibujar_grafico(
            estado.datos(), estado.grafico.leer_opciones(),
            pagina_del_dibujo(estado.pagina, estado.hojas))
    except ErrorEstadistica as error:
        raise ErrorDatos({INTERVALOS: unir((error, "."), "")}) from error
    except OverflowError as error:
        raise ErrorDatos({INTERVALOS: M_("El ancho es demasiado pequeño.")}) from error
    if dibujo.malla is None:
        raise ErrorDatos({GENERAL: dibujo.avisos[-1]})
    return GraficoTerminado(estado, dibujo)
