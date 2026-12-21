"""Malla de puntos braille de una página.

Las posiciones en mm se miden desde el primer punto de la malla (fila 0,
columna 0): x hacia la derecha y y hacia abajo.
"""

from collections.abc import Iterable

import numpy as np

from imabraille.nucleo.pagina import Pagina

# Peso de cada punto de una celda Unicode (4 filas × 2 columnas), U+2800.
_PESOS_UNICODE = np.array([[0x01, 0x08], [0x02, 0x10], [0x04, 0x20], [0x40, 0x80]])
_BASE_UNICODE = 0x2800


class MallaPuntos:
    """Puntos activos de una página sobre un array booleano (filas, columnas)."""

    def __init__(self, pagina: Pagina) -> None:
        self.pagina = pagina
        self._puntos = np.zeros((pagina.filas, pagina.columnas), dtype=bool)
        self._paso = round(pagina.distancia_mm * 100)

    @property
    def filas(self) -> int:
        return self._puntos.shape[0]

    @property
    def columnas(self) -> int:
        return self._puntos.shape[1]

    @property
    def matriz(self) -> np.ndarray:
        """Vista de solo lectura del array booleano."""
        vista = self._puntos.view()
        vista.flags.writeable = False
        return vista

    def tiene(self, fila: int, columna: int) -> bool:
        """Indica si el punto está activo."""
        self._comprobar(fila, columna)
        return bool(self._puntos[fila, columna])

    def poner(self, fila: int, columna: int) -> None:
        """Activa el punto."""
        self._comprobar(fila, columna)
        self._puntos[fila, columna] = True

    def quitar(self, fila: int, columna: int) -> None:
        """Desactiva el punto."""
        self._comprobar(fila, columna)
        self._puntos[fila, columna] = False

    def con_puntos(self, puntos: Iterable[tuple[int, int]]) -> "MallaPuntos":
        """Malla nueva con estos puntos, además de los que ya hay."""
        nueva = MallaPuntos(self.pagina)
        nueva._puntos = self._puntos.copy()
        for fila, columna in puntos:
            nueva.poner(fila, columna)
        return nueva

    def contar(self) -> int:
        """Número de puntos activos."""
        return int(self._puntos.sum())

    def punto_a_mm(self, fila: int, columna: int) -> tuple[float, float]:
        """Posición (x, y) en mm del punto."""
        self._comprobar(fila, columna)
        return columna * self._paso / 100, fila * self._paso / 100

    def mm_a_punto(self, x_mm: float, y_mm: float) -> tuple[int, int] | None:
        """Punto (fila, columna) más cercano a (x, y), o None si cae fuera."""
        columna = self._redondear(round(x_mm * 100))
        fila = self._redondear(round(y_mm * 100))
        if 0 <= fila < self.filas and 0 <= columna < self.columnas:
            return fila, columna
        return None

    def a_texto_braille(self) -> str:
        """Texto con caracteres braille Unicode, una línea por fila de celdas."""
        relleno_f = -self.filas % 4
        relleno_c = -self.columnas % 2
        puntos = np.pad(self._puntos, ((0, relleno_f), (0, relleno_c)))
        celdas = puntos.reshape(puntos.shape[0] // 4, 4, puntos.shape[1] // 2, 2)
        codigos = np.einsum("aibj,ij->ab", celdas.astype(int), _PESOS_UNICODE)
        return "\n".join(
            "".join(chr(_BASE_UNICODE + int(c)) for c in fila) for fila in codigos
        )

    def _redondear(self, centesimas: int) -> int:
        """Índice del punto más cercano; los empates van al índice mayor."""
        return (centesimas + self._paso // 2) // self._paso

    def _comprobar(self, fila: int, columna: int) -> None:
        if not (0 <= fila < self.filas and 0 <= columna < self.columnas):
            raise IndexError(f"Punto fuera de la malla: fila {fila}, columna {columna}.")
