"""Polilíneas de la curva en mm, con muestreo adaptativo y cortadas donde no es continua."""

import numpy as np

from .estudio import evaluar
from .modelo import Funcion
from .numerico import Funcion1D
from .puntos import cortes
from .resultados import Estudio
from .ventana import Escala

MUESTRAS_POR_COLUMNA = 4
NIVELES = 12
MAX_MUESTRAS = 200_000  # una curva que necesite más no se puede leer al tacto
_PASOS_SALTO = 60


def polilineas(funcion: Funcion, estudio: Estudio, escala: Escala) -> list[np.ndarray]:
    """Trozos continuos de la curva dentro de la ventana, con los puntos (x, y) en mm."""
    v = escala.ventana
    alto_fila = (v.y_max - v.y_min) / escala.puntos_y
    interrupciones = cortes(estudio, v.x_min, v.x_max)

    def visible(xs: np.ndarray) -> np.ndarray:
        """f, recortada poco más allá de la ventana: fuera no importa cuánto salte."""
        return np.clip(evaluar(funcion, xs), v.y_min - 2 * alto_fila, v.y_max + 2 * alto_fila)

    trozos: list[np.ndarray] = []
    for tramo in funcion.tramos:
        a = max(float(tramo.inferior.valor), v.x_min)
        b = min(float(tramo.superior.valor), v.x_max)
        if a >= b:
            continue
        bordes = [a, *(c for c in interrupciones if a < c < b), b]
        for p, q in zip(bordes, bordes[1:]):
            # Justo en los bordes f puede no existir o valer otra cosa.
            hueco = min(1e-9 * max(1.0, abs(p), abs(q)), (q - p) / 1000)
            columnas = (q - p) / (v.x_max - v.x_min) * escala.puntos_x
            cuantas = int(np.ceil(MUESTRAS_POR_COLUMNA * columnas)) + 2
            xs, ys = _refinar(visible, np.linspace(p + hueco, q - hueco, cuantas), alto_fila)
            for i, j in _continuos(visible, xs, ys, alto_fila):
                trozos += recortar(xs[i:j], ys[i:j], v.y_min, v.y_max)
    return [escala.a_mm(t[:, 0], t[:, 1]) for t in trozos]


def recortar(
    xs: np.ndarray, ys: np.ndarray, y_min: float, y_max: float
) -> list[np.ndarray]:
    """Partes de la polilínea entre y_min e y_max, con los puntos de salida interpolados."""
    for borde in (y_min, y_max):
        d = ys - borde
        i = np.flatnonzero(d[:-1] * d[1:] < 0)
        salida = xs[i] + (xs[i + 1] - xs[i]) * d[i] / (d[i] - d[i + 1])
        xs, ys = np.insert(xs, i + 1, salida), np.insert(ys, i + 1, borde)
    dentro = np.concatenate([[False], (ys >= y_min) & (ys <= y_max), [False]])
    cambios = np.flatnonzero(dentro[:-1] != dentro[1:])
    return [
        np.column_stack([xs[i:j], ys[i:j]])
        for i, j in zip(cambios[::2], cambios[1::2]) if j - i > 1
    ]


def _refinar(
    f: Funcion1D, xs: np.ndarray, alto_fila: float
) -> tuple[np.ndarray, np.ndarray]:
    """Añade puntos medios donde la curva sube o baja más de una fila, o deja de existir."""
    ys = f(xs)
    for _ in range(NIVELES):
        falta = np.isnan(ys)
        dividir = np.flatnonzero(
            (np.abs(np.diff(ys)) > alto_fila) | (falta[:-1] != falta[1:])
        )
        if not dividir.size or xs.size + dividir.size > MAX_MUESTRAS:
            break
        medios = (xs[dividir] + xs[dividir + 1]) / 2
        xs = np.insert(xs, dividir + 1, medios)
        ys = np.insert(ys, dividir + 1, f(medios))
    return xs, ys


def _continuos(
    f: Funcion1D, xs: np.ndarray, ys: np.ndarray, alto_fila: float
) -> list[tuple[int, int]]:
    """Índices [i, j) de cada parte sin valores que falten ni saltos."""
    roto = np.isnan(ys[:-1]) | np.isnan(ys[1:])
    dudosos = np.flatnonzero(np.abs(np.diff(ys)) > alto_fila)
    roto[dudosos] = _hay_salto(f, xs[dudosos], xs[dudosos + 1], alto_fila)
    limites = [0, *(np.flatnonzero(roto) + 1), xs.size]
    return list(zip(limites, limites[1:]))


def _hay_salto(f: Funcion1D, a: np.ndarray, b: np.ndarray, alto_fila: float) -> np.ndarray:
    """Si la diferencia entre f(a) y f(b) sigue al acercarlos: no es una cuesta, es un salto."""
    ya, yb = f(a), f(b)
    falta = np.zeros(a.shape, dtype=bool)
    for _ in range(_PASOS_SALTO):
        medio = (a + b) / 2
        ym = f(medio)
        falta |= np.isnan(ym)
        izquierda = np.abs(ym - ya) >= np.abs(yb - ym)
        a, ya = np.where(izquierda, a, medio), np.where(izquierda, ya, ym)
        b, yb = np.where(izquierda, medio, b), np.where(izquierda, ym, yb)
    return falta | ~(np.abs(yb - ya) <= alto_fila)
