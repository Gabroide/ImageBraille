"""Sitios libres de un gráfico para papel microcapsulado y tramas que caben en ellos.

Para saber qué está libre se dibuja todo en una máscara de píxeles, que no sale en el PDF.
"""

import math

import cv2
import numpy as np

from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.regiones.tramas import MARGEN_TRAMA, patron
from imabraille.nucleo.vectorial import RegionVectorial, Vectorial

# Una raya de trama más corta no se reconoce.
_RAYA_MIN_MM = 2.0
# Cada cuántas distancias de la malla se repiten las rayas: horizontales, verticales y diagonales.
_RAYAS = {
    Trama.HORIZONTAL: (3, 0, 0), Trama.VERTICAL: (0, 3, 0), Trama.DIAGONAL: (0, 0, 4),
    Trama.CUADRICULA: (4, 4, 0)}
_PX_POR_MM = 4
_BORDE_PX = 40

Mm = tuple[float, float]
Segmento = tuple[Mm, Mm]


class Mascara:
    """Dibujo en píxeles de los sitios ocupados, algo mayor que la malla."""

    def __init__(self, ancho_mm: float, alto_mm: float) -> None:
        self.ancho_mm, self.alto_mm = ancho_mm, alto_mm
        self.px = np.zeros(
            [math.ceil(mm * _PX_POR_MM) + 2 * _BORDE_PX + 1 for mm in (alto_mm, ancho_mm)], np.uint8)

    @staticmethod
    def a_px(mm: np.ndarray | Mm) -> np.ndarray:
        return np.rint(np.asarray(mm) * _PX_POR_MM).astype(np.int32) + _BORDE_PX

    def linea(
        self, mm: np.ndarray, grosor_mm: float, cerrada: bool = False, valor: int = 1
    ) -> None:
        cv2.polylines(
            self.px, [self.a_px(mm)], cerrada, valor, max(math.ceil(grosor_mm * _PX_POR_MM), 1))

    def circulo(self, mm: Mm, radio_mm: float, valor: int = 1) -> None:
        cv2.circle(
            self.px, self.a_px(mm).tolist(), math.ceil(radio_mm * _PX_POR_MM), valor, cv2.FILLED)

    def cerca(self, radio_mm: float) -> np.ndarray:
        """Sitios con algo dibujado a esa distancia o menos."""
        return _dilatar(self.px, radio_mm)

    def libre_en(self, region: RegionVectorial, margen_mm: float) -> np.ndarray:
        """Interior de la región, lejos de su contorno y de lo dibujado."""
        interior = np.zeros_like(self.px)
        for valor, poligono in (
            (1, region.region.exterior), *((0, hueco) for hueco in region.region.huecos)
        ):
            cv2.fillPoly(interior, [self.a_px(poligono)], valor)
        return interior.astype(bool) & ~_dilatar(self.px | (1 - interior), margen_mm)


def _dilatar(px: np.ndarray, radio_mm: float) -> np.ndarray:
    lado = 2 * math.ceil(radio_mm * _PX_POR_MM) + 1
    nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (lado, lado))
    return cv2.dilate(px, nucleo).astype(bool)


def tramas_libres(
    vectorial: Vectorial, ocupado: Mascara, paso: float, tamano: tuple[int, int]
) -> tuple[tuple[Segmento, ...], tuple[Mm, ...]]:
    """Rayas y puntos con la separación que tienen en la malla, con su mismo margen."""
    rayas: list[Segmento] = []
    puntos: list[Mm] = []
    f0, c0 = vectorial.esquina
    filas, columnas = tamano
    for region in vectorial.regiones:
        libre, trama = ocupado.libre_en(region, MARGEN_TRAMA * paso), region.region.trama
        if trama not in _RAYAS:
            en_malla = patron(trama, f0 + filas, c0 + columnas)[f0:, c0:]
            for f, c in np.argwhere(en_malla).tolist():
                x, y = Mascara.a_px((c * paso, f * paso))
                if libre[y, x]:
                    puntos.append((c * paso, f * paso))
            continue
        cada_fila, cada_columna, cada_diagonal = _RAYAS[trama]
        ancho, alto = (columnas - 1) * paso, (filas - 1) * paso
        enteras: list[Segmento] = []
        if cada_fila:
            enteras += [
                ((0.0, f * paso), (ancho, f * paso))
                for f in range(-f0 % cada_fila, filas, cada_fila)]
        if cada_columna:
            enteras += [
                ((c * paso, 0.0), (c * paso, alto))
                for c in range(-c0 % cada_columna, columnas, cada_columna)]
        if cada_diagonal:
            for suma in range(-(f0 + c0) % cada_diagonal, filas + columnas - 1, cada_diagonal):
                arriba, abajo = max(0, suma - columnas + 1), min(filas - 1, suma)
                enteras.append((
                    ((suma - arriba) * paso, arriba * paso), ((suma - abajo) * paso, abajo * paso)))
        for raya in enteras:
            rayas += _partes_libres(raya, libre)
    return tuple(rayas), tuple(puntos)


def _partes_libres(raya: Segmento, libre: np.ndarray) -> list[Segmento]:
    inicio, fin = map(np.array, raya)
    largo = float(np.hypot(*(fin - inicio)))
    if largo < _RAYA_MIN_MM:
        return []
    muestras = np.linspace(inicio, fin, math.ceil(largo * _PX_POR_MM) + 1)
    x, y = Mascara.a_px(muestras).T
    dentro = np.concatenate([[False], libre[y, x], [False]])
    cambios = np.flatnonzero(dentro[1:] != dentro[:-1])
    partes = [(muestras[i], muestras[j - 1]) for i, j in zip(cambios[::2], cambios[1::2])]
    return [
        (tuple(p.tolist()), tuple(q.tolist())) for p, q in partes
        if np.hypot(*(q - p)) >= _RAYA_MIN_MM]
