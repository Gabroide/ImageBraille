"""Geometría de un dibujo en mm de la malla: líneas, símbolos, claves y regiones sin convertir en puntos.

Es lo que se dibuja en el papel microcapsulado. Cada dibujo la apunta en un `Vectores` mientras
rellena su malla, y viaja con el origen de los puntos.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum, auto

import numpy as np

from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.modelo import Region

# Muestras de una línea para saber por dónde pasa.
_PASO_MM = 0.25

Punto = tuple[int, int]


class TipoTrazo(Enum):
    """Patrón de una línea. Los tres primeros se llaman como los de `Estilo`."""

    CONTINUA = auto()
    DISCONTINUA = auto()
    PUNTEADA = auto()
    ASINTOTA = auto()


class TipoSimbolo(Enum):
    """Se llaman como los de `JuegoSimbolos`."""

    INCLUIDO = auto()
    EXCLUIDO = auto()
    NOTABLE = auto()


@dataclass(frozen=True)
class TrazoVectorial:
    """Polilínea (x, y). Sin `grosor_mm`, el que elija el usuario.

    Aquí y en lo demás, `puntos` son los de la malla que lo representan: si se borran todos a
    mano, no se dibuja.
    """

    mm: np.ndarray
    tipo: TipoTrazo = TipoTrazo.CONTINUA
    cerrado: bool = False
    grosor_mm: float | None = None
    puntos: frozenset[Punto] = field(default=frozenset(), repr=False)


@dataclass(frozen=True)
class SimboloVectorial:
    """Símbolo centrado en `mm`."""

    mm: tuple[float, float]
    tipo: TipoSimbolo
    puntos: frozenset[Punto] = field(default=frozenset(), repr=False)


@dataclass(frozen=True)
class ClaveVectorial:
    """Letras de una clave y lugar al que se refiere, también si no cabía en la malla."""

    mm: tuple[float, float]
    texto: str
    puntos: frozenset[Punto] = field(default=frozenset(), repr=False)


@dataclass(frozen=True)
class RegionVectorial:
    """Región con trama."""

    region: Region
    puntos: frozenset[Punto] = field(default=frozenset(), repr=False)


@dataclass(frozen=True)
class Vectorial:
    """Todo el dibujo. `generados` son los puntos de su malla antes de editarla a mano.

    `sueltos` son puntos (x, y) que no forman líneas, como los de la cuadrícula. En una hoja de un
    dibujo repartido, `esquina` es su primer punto en la malla grande, para que las tramas sigan de
    una a otra, y `limites` (x0, y0, x1, y1), la parte que se dibuja.
    """

    trazos: tuple[TrazoVectorial, ...] = ()
    simbolos: tuple[SimboloVectorial, ...] = ()
    claves: tuple[ClaveVectorial, ...] = ()
    regiones: tuple[RegionVectorial, ...] = ()
    sueltos: tuple[tuple[float, float], ...] = ()
    generados: frozenset[Punto] = field(default=frozenset(), repr=False)
    esquina: Punto = (0, 0)
    limites: tuple[float, float, float, float] | None = None

    def con(self, encima: "Vectorial", malla: MallaPuntos) -> "Vectorial":
        """Este dibujo con otro encima. `malla` es la que los reúne."""
        return _ajustar(replace(
            self, trazos=self.trazos + encima.trazos, simbolos=self.simbolos + encima.simbolos,
            claves=self.claves + encima.claves, regiones=self.regiones + encima.regiones,
            sueltos=self.sueltos + encima.sueltos), puntos_de(malla))

    def vigente(self, malla: MallaPuntos) -> "Vectorial":
        """Sin lo que se ha borrado entero a mano en la malla editada."""
        quedan = puntos_de(malla)

        def vivos(elementos: tuple) -> tuple:
            return tuple(e for e in elementos if not e.puntos or e.puntos & quedan)

        return replace(
            self, trazos=vivos(self.trazos), simbolos=vivos(self.simbolos),
            claves=vivos(self.claves), regiones=vivos(self.regiones))

    def recortar(self, inicio: Punto, fin: Punto, distancia_mm: float) -> "Vectorial":
        """La parte que va del punto `inicio` al `fin`, medida desde el primero."""
        dy, dx = (n * distancia_mm for n in inicio)
        ancho, alto = (fin[1] - inicio[1]) * distancia_mm, (fin[0] - inicio[0]) * distancia_mm

        def dentro(punto: Punto) -> bool:
            return inicio[0] <= punto[0] <= fin[0] and inicio[1] <= punto[1] <= fin[1]

        def mover(puntos: Iterable[Punto]) -> frozenset[Punto]:
            return frozenset((f - inicio[0], c - inicio[1]) for f, c in puntos if dentro((f, c)))

        def mm(lugar: tuple[float, float]) -> tuple[float, float]:
            return lugar[0] - dx, lugar[1] - dy

        def en_hoja(lugar: tuple[float, float]) -> bool:
            x, y = mm(lugar)
            return -1e-6 <= x <= ancho + 1e-6 and -1e-6 <= y <= alto + 1e-6

        # Las líneas, los símbolos y las regiones que salen de la hoja los cortan los límites.
        return replace(
            self,
            trazos=tuple(
                replace(t, mm=t.mm - (dx, dy), puntos=mover(t.puntos)) for t in self.trazos),
            simbolos=tuple(
                replace(s, mm=mm(s.mm), puntos=mover(s.puntos)) for s in self.simbolos),
            claves=tuple(
                replace(c, mm=mm(c.mm), puntos=mover(c.puntos))
                for c in self.claves if en_hoja(c.mm)),
            regiones=tuple(
                RegionVectorial(
                    replace(
                        r.region, exterior=tuple(map(mm, r.region.exterior)),
                        huecos=tuple(tuple(map(mm, hueco)) for hueco in r.region.huecos)),
                    mover(r.puntos))
                for r in self.regiones),
            sueltos=tuple(mm(p) for p in self.sueltos if en_hoja(p)),
            generados=mover(self.generados), esquina=inicio, limites=(0.0, 0.0, ancho, alto))


class Vectores:
    """Apunta la geometría mientras se dibuja."""

    def __init__(self) -> None:
        self._trazos: list[TrazoVectorial] = []
        self._simbolos: list[SimboloVectorial] = []
        self._claves: list[ClaveVectorial] = []
        self._regiones: list[RegionVectorial] = []
        self._sueltos: list[tuple[float, float]] = []

    def trazo(
        self, mm: np.ndarray, puntos: Iterable[Punto] = (), tipo: TipoTrazo = TipoTrazo.CONTINUA,
        cerrado: bool = False, grosor_mm: float | None = None,
    ) -> None:
        """Una línea y los puntos por los que pasa en la malla."""
        self._trazos.append(TrazoVectorial(
            np.asarray(mm, dtype=float), tipo, cerrado, grosor_mm, frozenset(puntos)))

    def curva(
        self, mm: np.ndarray, puntos: Iterable[Punto], tipo: TipoTrazo, continuo: np.ndarray,
        distancia_mm: float,
    ) -> None:
        """Una línea que no lleva huecos donde lo marca `continuo`, del tamaño de la malla."""
        puntos = frozenset(puntos)
        self.trazo(mm, puntos, tipo)
        if tipo is not TipoTrazo.CONTINUA:
            for parte in partes_en(mm, continuo, distancia_mm):
                self.trazo(parte, puntos)

    def trazo_en_malla(self, vertices: Sequence[Punto], malla: MallaPuntos) -> None:
        """Una línea continua con los vértices en puntos de la malla, aunque alguno quede fuera."""
        paso = malla.pagina.distancia_mm
        self.trazo(np.array([(c * paso, f * paso) for f, c in vertices]), vertices)

    def simbolo(
        self, mm: tuple[float, float], tipo: TipoSimbolo, puntos: Iterable[Punto] = ()
    ) -> None:
        self._simbolos.append(
            SimboloVectorial((float(mm[0]), float(mm[1])), tipo, frozenset(puntos)))

    def clave(self, mm: tuple[float, float], texto: str, puntos: Iterable[Punto] = ()) -> None:
        self._claves.append(ClaveVectorial(mm, texto, frozenset(puntos)))

    def region(self, region: Region, puntos: Iterable[Punto] = ()) -> None:
        self._regiones.append(RegionVectorial(region, frozenset(puntos)))

    def suelto(self, mm: tuple[float, float]) -> None:
        self._sueltos.append(mm)

    def vectorial(self, malla: MallaPuntos) -> Vectorial | None:
        """La geometría apuntada, con la malla ya terminada. None si no hay nada."""
        partes = [
            tuple(p) for p in (
                self._trazos, self._simbolos, self._claves, self._regiones, self._sueltos)]
        return _ajustar(Vectorial(*partes), puntos_de(malla)) if any(partes) else None


def puntos_de(malla: MallaPuntos) -> frozenset[Punto]:
    """Los puntos activos."""
    return frozenset(map(tuple, np.argwhere(malla.matriz).tolist()))


def partes_en(mm: np.ndarray, mascara: np.ndarray, distancia_mm: float) -> list[np.ndarray]:
    """Trozos de la polilínea que pasan por los puntos marcados en `mascara`, del tamaño de la malla."""
    largos = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(mm, axis=0).T))])
    if largos[-1] == 0:
        return []
    donde = np.union1d(largos, np.arange(0, largos[-1], _PASO_MM))
    muestras = np.column_stack([np.interp(donde, largos, mm[:, eje]) for eje in (0, 1)])
    columnas, filas = (
        np.clip(np.rint(muestras[:, eje] / distancia_mm).astype(int), 0, mascara.shape[1 - eje] - 1)
        for eje in (0, 1))
    dentro = np.concatenate([[False], mascara[filas, columnas], [False]])
    cambios = np.flatnonzero(dentro[1:] != dentro[:-1])
    return [
        muestras[i:j] for i, j in zip(cambios[::2], cambios[1::2]) if j - i > 1]


def _ajustar(vectorial: Vectorial, generados: frozenset[Punto]) -> Vectorial:
    """Quita de cada elemento los puntos que no han quedado en la malla."""
    def ajustados(elementos: tuple) -> tuple:
        return tuple(replace(e, puntos=e.puntos & generados) for e in elementos)

    return replace(
        vectorial, trazos=ajustados(vectorial.trazos), simbolos=ajustados(vectorial.simbolos),
        claves=ajustados(vectorial.claves), regiones=ajustados(vectorial.regiones),
        generados=generados)
