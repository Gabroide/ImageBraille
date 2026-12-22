"""Lo que propone la revisión y cómo se aplica, cada propuesta en un solo paso de deshacer."""

from dataclasses import dataclass, field, replace
from enum import Enum, auto

from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.regiones.modelo import Trama

from .origen import Panel, Punto


class TipoAccion(Enum):
    """Qué cambia: la edición, las opciones o, en las dos últimas, nada."""

    BORRAR = auto()
    SIMPLIFICAR = auto()
    ESCALAR = auto()
    REASIGNAR = auto()
    DIVIDIR = auto()  # en varias hojas
    ABRIR = auto()  # el panel donde se resuelve


@dataclass(frozen=True)
class Accion:
    """Propuesta con sus parámetros; cada tipo usa los suyos. `texto` dice qué hará.

    BORRAR, `puntos`; SIMPLIFICAR, lo que suben `tolerancia_mm` y `longitud_mm`; ESCALAR,
    `factor`; REASIGNAR, la trama de cada región por su identificador; ABRIR, `panel`.
    """

    tipo: TipoAccion
    texto: str
    puntos: frozenset[Punto] = field(default=frozenset(), repr=False)
    tolerancia_mm: float = 0.0
    longitud_mm: float = 0.0
    factor: float = 1.0
    tramas: tuple[tuple[str, Trama], ...] = ()
    panel: Panel | None = None


@dataclass(frozen=True)
class Ajustes:
    """Opciones del gráfico que cambian las propuestas.

    `filtro` solo lo tienen las imágenes, `escala` multiplica el tamaño del dibujo y `tramas` son
    las elegidas para las regiones, por su identificador.
    """

    filtro: OpcionesFiltro | None = None
    escala: float = 1.0
    tramas: tuple[tuple[str, Trama], ...] = ()


class Aplicador:
    """Aplica propuestas sobre la edición y los ajustes, y las deshace en orden inverso."""

    def __init__(self, edicion: CapaEdicion, ajustes: Ajustes) -> None:
        self.edicion, self.ajustes = edicion, ajustes
        self._pasos: list[Ajustes | None] = []  # None: el paso está en la edición

    def aplicar(self, accion: Accion) -> bool:
        """False si no cambia nada: porque no hay qué cambiar o porque le toca a la interfaz."""
        if accion.tipo is TipoAccion.BORRAR:
            antes = self.edicion.borrados
            self.edicion.borrar_varios(accion.puntos)
            if self.edicion.borrados == antes:
                return False
            self._pasos.append(None)
            return True
        nuevos = _ajustar(self.ajustes, accion)
        if nuevos == self.ajustes:
            return False
        self._pasos.append(self.ajustes)
        self.ajustes = nuevos
        return True

    def deshacer(self) -> bool:
        """Deshace la última propuesta aplicada. False si no queda ninguna."""
        if not self._pasos:
            return False
        previos = self._pasos.pop()
        if previos is None:
            self.edicion.deshacer()
        else:
            self.ajustes = previos
        return True


def _ajustar(ajustes: Ajustes, accion: Accion) -> Ajustes:
    if accion.tipo is TipoAccion.SIMPLIFICAR and ajustes.filtro is not None:
        filtro = ajustes.filtro
        return replace(ajustes, filtro=replace(
            filtro, tolerancia_mm=filtro.tolerancia_mm + accion.tolerancia_mm,
            longitud_min_mm=filtro.longitud_min_mm + accion.longitud_mm))
    if accion.tipo is TipoAccion.ESCALAR:
        return replace(ajustes, escala=ajustes.escala * accion.factor)
    if accion.tipo is TipoAccion.REASIGNAR:
        return replace(ajustes, tramas=tuple((dict(ajustes.tramas) | dict(accion.tramas)).items()))
    return ajustes
