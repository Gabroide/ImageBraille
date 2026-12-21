"""Resultado del estudio de una función, por apartados."""

from dataclasses import dataclass
from enum import Enum

from .numeros import Valor


@dataclass(frozen=True)
class Intervalo:
    """Intervalo de números. Si los extremos coinciden y están incluidos, un solo punto."""

    inferior: Valor
    superior: Valor
    incluye_inferior: bool = False
    incluye_superior: bool = False


@dataclass(frozen=True)
class Punto:
    """Punto (x, y) de la gráfica."""

    x: Valor
    y: Valor


class Signo(Enum):
    NEGATIVO = -1
    NULO = 0
    POSITIVO = 1


class Monotonia(Enum):
    DECRECIENTE = -1
    CONSTANTE = 0
    CRECIENTE = 1


class Curvatura(Enum):
    HACIA_ABAJO = -1
    RECTA = 0
    HACIA_ARRIBA = 1


@dataclass(frozen=True)
class Zona:
    """Intervalo en el que se mantiene un signo, una monotonía o una curvatura."""

    intervalo: Intervalo
    clase: Signo | Monotonia | Curvatura


class TipoDiscontinuidad(Enum):
    EVITABLE = "evitable"
    SALTO = "salto finito"
    INFINITA = "infinita"
    EXTREMO = "extremo del dominio"
    SIN_LIMITE = "sin límite lateral"


@dataclass(frozen=True)
class Discontinuidad:
    """`valor` es None si el punto no está en el dominio; un límite, si no existe."""

    x: Valor
    tipo: TipoDiscontinuidad
    limite_izquierda: Valor | None
    limite_derecha: Valor | None
    valor: Valor | None


@dataclass(frozen=True)
class Derivabilidad:
    """Derivadas laterales en un punto: ±∞ si la tangente es vertical, None si no existen."""

    x: Valor
    derivada_izquierda: Valor | None
    derivada_derecha: Valor | None
    derivable: bool


@dataclass(frozen=True)
class Union:
    """Punto común de dos tramos seguidos."""

    x: Valor
    valor: Valor | None
    limite_izquierda: Valor | None
    limite_derecha: Valor | None
    continua: bool
    derivabilidad: Derivabilidad


@dataclass(frozen=True)
class ExtremoRelativo:
    """Máximo o mínimo local en un punto interior del dominio."""

    punto: Punto
    es_maximo: bool


class Alcance(Enum):
    ALCANZADO = "alcanzado"
    NO_ALCANZADO = "no alcanzado"
    NO_ACOTADA = "no acotada"


@dataclass(frozen=True)
class ExtremoAbsoluto:
    """Máximo o supremo, o mínimo o ínfimo: `valor` es ±∞ si no está acotada.

    `puntos` e `intervalos` dicen dónde se alcanza.
    """

    valor: Valor
    alcance: Alcance
    puntos: tuple[Valor, ...] = ()
    intervalos: tuple[Intervalo, ...] = ()


@dataclass(frozen=True)
class AsintotaVertical:
    """Con los límites laterales; None en el lado donde no hay función o no hay límite."""

    x: Valor
    limite_izquierda: Valor | None
    limite_derecha: Valor | None


@dataclass(frozen=True)
class Asintota:
    """Recta y = pendiente·x + ordenada; horizontal si la pendiente es 0."""

    pendiente: Valor
    ordenada: Valor
    en_menos_infinito: bool
    en_mas_infinito: bool


class Simetria(Enum):
    PAR = "par"
    IMPAR = "impar"
    NINGUNA = "ninguna"


class Apartado(Enum):
    DOMINIO = "dominio"
    RAICES = "cortes y signo"
    MONOTONIA = "monotonía, extremos y recorrido"
    CURVATURA = "curvatura"
    SIMETRIA = "simetría"
    PERIODO = "periodo"


@dataclass(frozen=True)
class Repeticion:
    """Lo estudiado en `base` se repite cada `periodo`, hacia los lados que se indican."""

    periodo: Valor
    base: Intervalo
    hacia_izquierda: bool
    hacia_derecha: bool


@dataclass(frozen=True)
class Estudio:
    """Estudio completo. Cada `Valor` indica si es exacto.

    `aproximados` son los apartados en los que se ha buscado con el método numérico, así que
    podría faltar algún resultado. Si hay `repeticiones`, los demás apartados solo detallan un
    periodo. `limitado` son los intervalos estudiados cuando hay demasiados puntos que listar.
    """

    dominio: tuple[Intervalo, ...]
    recorrido: tuple[Intervalo, ...]
    raices: tuple[Valor, ...]
    corte_y: Valor | None
    signo: tuple[Zona, ...]
    discontinuidades: tuple[Discontinuidad, ...]
    uniones: tuple[Union, ...]
    no_derivables: tuple[Derivabilidad, ...]
    monotonia: tuple[Zona, ...]
    extremos: tuple[ExtremoRelativo, ...]
    maximo: ExtremoAbsoluto | None
    minimo: ExtremoAbsoluto | None
    curvatura: tuple[Zona, ...]
    inflexiones: tuple[Punto, ...]
    verticales: tuple[AsintotaVertical, ...]
    asintotas: tuple[Asintota, ...]
    simetria: Simetria
    periodo: Valor | None
    repeticiones: tuple[Repeticion, ...]
    limitado: tuple[Intervalo, ...]
    aproximados: frozenset[Apartado]
