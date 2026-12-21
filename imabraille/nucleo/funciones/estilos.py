"""Estilos de línea: puntos que se dibujan y huecos a lo largo del recorrido de una curva."""

from collections.abc import Iterable, Sequence

import numpy as np

from .modelo import Estilo
from .simbolos import Posicion

# Puntos encendidos y huecos seguidos.
Patron = tuple[int, int]

PATRONES: dict[Estilo, Patron] = {
    Estilo.CONTINUA: (1, 0), Estilo.DISCONTINUA: (4, 2), Estilo.PUNTEADA: (1, 1),
}
PATRON_ASINTOTA: Patron = (1, 3)
# Alrededor de un cruce, las curvas se dibujan continuas.
RADIO_CRUCE = 3


def aplicar_patron(
    recorrido: Sequence[Posicion], patron: Patron, continuo: np.ndarray | None = None
) -> list[Posicion]:
    """Puntos que se dibujan. Se cuentan los recorridos, así la pendiente no cambia el patrón.

    `continuo` marca los lugares de la malla donde no se dejan huecos.
    """
    encendidos, huecos = patron
    return [
        punto for i, punto in enumerate(recorrido)
        if i % (encendidos + huecos) < encendidos or (continuo is not None and continuo[punto])
    ]


def zona_de_cruces(
    cruces: Iterable[Posicion], tapado: int, filas: int, columnas: int
) -> np.ndarray:
    """Lugares sin huecos: `RADIO_CRUCE` puntos más allá de los que tapa el símbolo del cruce."""
    zona = np.zeros((filas, columnas), dtype=bool)
    radio = tapado + RADIO_CRUCE
    for fila, columna in cruces:
        zona[
            max(fila - radio, 0):fila + radio + 1, max(columna - radio, 0):columna + radio + 1
        ] = True
    return zona
