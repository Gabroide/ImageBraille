"""Edición manual de puntos, guardada aparte de la malla generada."""

from collections.abc import Iterable

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

# Pasos que se pueden deshacer.
PASOS_DESHACER = 100

Punto = tuple[int, int]
_Estado = tuple[frozenset[Punto], frozenset[Punto]]


class CapaEdicion:
    """Puntos borrados y añadidos a mano. Cada operación es un paso de deshacer.

    Los borrados se guardan aunque la malla generada cambie, así que siguen
    borrados al cambiar los filtros.
    """

    def __init__(self) -> None:
        self.borrados: frozenset[Punto] = frozenset()
        self.anadidos: frozenset[Punto] = frozenset()
        self._deshacer: list[_Estado] = []
        self._rehacer: list[_Estado] = []

    @property
    def puede_deshacer(self) -> bool:
        return bool(self._deshacer)

    @property
    def puede_rehacer(self) -> bool:
        return bool(self._rehacer)

    @property
    def ultimo_paso(self) -> object | None:
        """Identifica la última operación que se puede deshacer; None si no queda ninguna."""
        return self._deshacer[-1] if self._deshacer else None

    def aplicar(self, generada: MallaPuntos) -> MallaPuntos:
        """Malla nueva: la generada sin los borrados y con los añadidos que caben."""
        resultado = MallaPuntos(generada.pagina)
        matriz = generada.matriz
        for fila, columna in zip(*np.nonzero(matriz)):
            if (int(fila), int(columna)) not in self.borrados:
                resultado.poner(int(fila), int(columna))
        for fila, columna in self.anadidos:
            if 0 <= fila < resultado.filas and 0 <= columna < resultado.columnas:
                resultado.poner(fila, columna)
        return resultado

    def poner(self, fila: int, columna: int) -> None:
        """Añade un punto a mano."""
        self._cambiar(frozenset(), frozenset({(fila, columna)}))

    def borrar(self, fila: int, columna: int) -> None:
        """Borra un punto."""
        self._cambiar(frozenset({(fila, columna)}), frozenset())

    def borrar_varios(self, puntos: Iterable[Punto]) -> None:
        """Borra varios puntos en un solo paso (por ejemplo, al arrastrar el borrador)."""
        self._cambiar(frozenset(puntos), frozenset())

    def borrar_rectangulo(
        self, generada: MallaPuntos, fila0: int, columna0: int, fila1: int, columna1: int
    ) -> None:
        """Borra los puntos visibles dentro del rectángulo, bordes incluidos."""
        visibles = self.aplicar(generada).matriz
        f0, f1 = sorted((fila0, fila1))
        c0, c1 = sorted((columna0, columna1))
        dentro = np.zeros_like(visibles)
        dentro[max(f0, 0):f1 + 1, max(c0, 0):c1 + 1] = True
        self._cambiar(_puntos(visibles & dentro), frozenset())

    def borrar_grupo(self, generada: MallaPuntos, fila: int, columna: int) -> None:
        """Borra el grupo de puntos visibles conectados (8 direcciones) con el dado."""
        visibles = self.aplicar(generada).matriz
        if not visibles[fila, columna]:
            return
        _, etiquetas = cv2.connectedComponents(visibles.astype(np.uint8), connectivity=8)
        self._cambiar(_puntos(etiquetas == etiquetas[fila, columna]), frozenset())

    def borrar_aislados(
        self, generada: MallaPuntos, conservar: frozenset[Punto] = frozenset()
    ) -> None:
        """Borra los puntos visibles sin ningún vecino en las 8 direcciones, salvo `conservar`."""
        visibles = self.aplicar(generada).matriz.astype(np.uint8)
        vecinos = cv2.filter2D(visibles, -1, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT)
        self._cambiar(_puntos((visibles == 1) & (vecinos == 1)) - conservar, frozenset())

    def restablecer(self) -> None:
        """Quita todos los cambios manuales."""
        self._guardar(frozenset(), frozenset())

    def deshacer(self) -> None:
        """Vuelve al estado anterior a la última operación."""
        if self._deshacer:
            self._rehacer.append(self._estado())
            self.borrados, self.anadidos = self._deshacer.pop()

    def rehacer(self) -> None:
        """Repite la última operación deshecha."""
        if self._rehacer:
            self._deshacer.append(self._estado())
            self.borrados, self.anadidos = self._rehacer.pop()

    def _estado(self) -> _Estado:
        return self.borrados, self.anadidos

    def _cambiar(self, borrar: frozenset[Punto], poner: frozenset[Punto]) -> None:
        if borrar or poner:
            self._guardar(
                (self.borrados - poner) | borrar, (self.anadidos - borrar) | poner
            )

    def _guardar(self, borrados: frozenset[Punto], anadidos: frozenset[Punto]) -> None:
        if (borrados, anadidos) == self._estado():
            return
        self._deshacer.append(self._estado())
        del self._deshacer[:-PASOS_DESHACER]
        self._rehacer.clear()
        self.borrados, self.anadidos = borrados, anadidos


def comprobar_puntos(puntos: Iterable[Punto], pagina: Pagina) -> None:
    """Lanza `ValueError` si algún punto queda fuera de la malla de la página."""
    filas, columnas = pagina.filas, pagina.columnas
    if any(not (0 <= fila < filas and 0 <= columna < columnas) for fila, columna in puntos):
        raise ValueError(M_("Hay puntos editados fuera de la página."))


def _puntos(mascara: np.ndarray) -> frozenset[Punto]:
    return frozenset((int(f), int(c)) for f, c in zip(*np.nonzero(mascara)))
