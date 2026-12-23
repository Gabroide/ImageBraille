"""Función definida por uno o varios tramos y gráfica de una o varias funciones."""

from collections.abc import Collection
from dataclasses import dataclass, field, replace
from enum import Enum, auto
from functools import cmp_to_key
from itertools import combinations

from sympy import Expr, oo

from imabraille.i18n import M_


MAX_FUNCIONES = 3


class ErrorFuncion(ValueError):
    """Límites, tramos o conjunto de funciones no válidos."""


@dataclass(frozen=True)
class Limite:
    """Extremo de un tramo: número real o ±∞ (`oo`, `-oo`), que siempre está excluido."""

    valor: Expr
    incluido: bool = False

    def __post_init__(self) -> None:
        if not self.valor.is_extended_real:
            raise ErrorFuncion(M_("Un límite debe ser un número real o infinito"))
        if self.valor.is_infinite and self.incluido:
            raise ErrorFuncion(M_("Un límite infinito no puede estar incluido"))


@dataclass(frozen=True)
class Tramo:
    """Expresión en x válida entre dos límites; sin ellos, en toda la recta."""

    expresion: Expr
    inferior: Limite = field(default=Limite(-oo))
    superior: Limite = field(default=Limite(oo))


@dataclass(frozen=True)
class Funcion:
    """Función con sus tramos, que se guardan de izquierda a derecha.

    Los errores numeran los tramos en el orden en que se dan.
    """

    tramos: tuple[Tramo, ...]
    nombre: str = "f"

    def __post_init__(self) -> None:
        if not self.tramos:
            raise ErrorFuncion(M_("La función necesita al menos un tramo"))
        for i, tramo in enumerate(self.tramos, 1):
            if _comparar(tramo.inferior.valor, tramo.superior.valor) >= 0:
                raise ErrorFuncion(
                    M_("Tramo {i}: el límite inferior debe ser menor que el superior", i=i)
                )
        for (i, uno), (j, otro) in combinations(enumerate(self.tramos, 1), 2):
            _comprobar_par(i, uno, j, otro)
        orden = cmp_to_key(lambda a, b: _comparar(a.inferior.valor, b.inferior.valor))
        object.__setattr__(self, "tramos", tuple(sorted(self.tramos, key=orden)))


class Estilo(Enum):
    """Cómo se dibuja la línea de una función."""

    CONTINUA = "continua"
    DISCONTINUA = "discontinua"
    PUNTEADA = "punteada"


class Ocultos(Enum):
    """Qué se hace con lo que está oculto en la versión del alumno."""

    IGUAL = auto()  # se dibuja como lo demás
    SIN_DIBUJAR = auto()
    DESTACADOS = auto()  # con otro estilo de línea, si queda alguno libre


def estilo_libre(propio: Estilo, usados: Collection[Estilo]) -> Estilo:
    """El propio si no lo usa nadie más; si no, el primero libre o, sin ninguno, el propio."""
    return next((e for e in (propio, *Estilo) if e not in usados), propio)


@dataclass(frozen=True)
class Curva:
    """Función de una gráfica con su estilo. La clave que la identifica es su nombre."""

    funcion: Funcion
    estilo: Estilo = Estilo.CONTINUA

    @property
    def clave(self) -> str:
        """Letra que se dibuja junto a la curva y con la que se nombra en el texto."""
        return self.funcion.nombre


@dataclass(frozen=True)
class Grafica:
    """De 1 a 3 funciones. Si hay varias, cada una lleva una clave y un estilo distintos.

    Si es `parcial`, faltan funciones que no se dibujan, y puede no quedar ninguna: solo los ejes.
    """

    curvas: tuple[Curva, ...]
    parcial: bool = False

    def __post_init__(self) -> None:
        if not (0 if self.parcial else 1) <= len(self.curvas) <= MAX_FUNCIONES:
            raise ErrorFuncion(M_(
                "Una gráfica lleva entre 1 y {max_funciones} funciones", max_funciones=MAX_FUNCIONES))
        if not self.varias:
            return
        claves = [c.clave for c in self.curvas]
        if any(len(c) != 1 or not "a" <= c <= "z" for c in claves):
            raise ErrorFuncion(M_("La clave de una función debe ser una letra de la a a la z"))
        if len(set(claves)) < len(claves):
            raise ErrorFuncion(M_("Cada función debe llevar una clave distinta"))
        if len({c.estilo for c in self.curvas}) < len(self.curvas):
            raise ErrorFuncion(M_("Cada función debe llevar un estilo de línea distinto"))

    @classmethod
    def de(cls, *funciones: Funcion) -> "Grafica":
        """Con los estilos en su orden. Si hay varias funciones, pasan a llamarse a, b y c."""
        if len(funciones) == 1:
            return cls((Curva(funciones[0]),))
        if len(funciones) > MAX_FUNCIONES:
            raise ErrorFuncion(M_(
                "Una gráfica lleva entre 1 y {max_funciones} funciones", max_funciones=MAX_FUNCIONES))
        return cls(tuple(
            Curva(replace(f, nombre=clave), estilo)
            for f, clave, estilo in zip(funciones, "abc", Estilo)
        ))

    @property
    def varias(self) -> bool:
        """Si hay más de una función, y entonces hacen falta claves y leyenda."""
        return self.parcial or len(self.curvas) > 1

    def sin(self, claves: Collection[str]) -> "Grafica":
        """Sin las funciones de esas claves. Las demás conservan la suya."""
        return Grafica(tuple(c for c in self.curvas if c.clave not in claves), parcial=True)


def _comprobar_par(i: int, uno: Tramo, j: int, otro: Tramo) -> None:
    """Dos tramos pueden tocarse en un punto si no lo incluyen los dos."""
    if _comparar(uno.inferior.valor, otro.inferior.valor) > 0:
        uno, otro = otro, uno
    contacto = _comparar(uno.superior.valor, otro.inferior.valor)
    if contacto > 0:
        raise ErrorFuncion(M_("Los tramos {i} y {j} se solapan", i=i, j=j))
    if contacto == 0 and uno.superior.incluido and otro.inferior.incluido:
        raise ErrorFuncion(
            M_("Los tramos {i} y {j} incluyen los dos el mismo punto: exclúyelo en uno de ellos", i=i, j=j)
        )


def _comparar(a: Expr, b: Expr) -> int:
    """-1, 0 o 1 según a sea menor, igual o mayor que b, también si se escriben distinto."""
    if a == b:
        return 0
    if a.is_infinite or b.is_infinite:
        return -1 if a == -oo or b == oo else 1
    diferencia = a - b
    if diferencia.equals(0):
        return 0
    return 1 if diferencia.evalf() > 0 else -1
