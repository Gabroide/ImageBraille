"""Paso de trazos y textos, ya en píxeles, a líneas, rótulos, regiones propuestas y vista previa."""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import cv2
import numpy as np

from imabraille.i18n import MN_
from imabraille.nucleo.importacion.modelo import Importacion
from imabraille.nucleo.importacion.raster import Incrustada
from imabraille.nucleo.linea import (
    Linea, color_dominante, identificadores_unicos, longitud, orientacion)
from imabraille.nucleo.regiones.modelo import EleccionRegion, Trama
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

# Con este brillo mínimo (0–255) un relleno es blanco: no se propone trama.
_BLANCO = 250


@dataclass(frozen=True, eq=False)
class Trazo:
    """Forma del dibujo: contornos (n × 2) y si están cerrados. Colores BGR, o None si no los tiene."""

    identificador: str
    nombre: str
    capa: str
    contornos: list[tuple[np.ndarray, bool]]
    color: tuple[int, int, int] | None
    relleno: tuple[int, int, int] | None
    grosor_px: float


@dataclass(frozen=True)
class Texto:
    """Texto y su caja (x0, y0, x1, y1) en unidades del dibujo original."""

    texto: str
    caja: tuple[float, float, float, float]


def componer(
    tamano: tuple[int, int], origen: tuple[float, float], escala: float, trazos: Sequence[Trazo],
    textos: Sequence[Texto], incrustadas: Sequence[Incrustada], avisos: Sequence[str],
    mm_por_px: float | None,
) -> Importacion:
    """Reúne todo. Los trazos ya están en píxeles; a lo demás se le aplican `origen` y `escala`."""
    ancho, alto = tamano
    imagen = np.full((alto, ancho, 3), 255, np.uint8)
    colocadas = tuple(filter(None, (i.colocar(origen, escala, tamano) for i in incrustadas)))
    for incrustada in colocadas:
        y, x = incrustada.y, incrustada.x
        filas, columnas = incrustada.imagen.shape[:2]
        imagen[y:y + filas, x:x + columnas] = incrustada.imagen
    lineas, nombres = [], {}
    # Número del último relleno que cubre cada píxel, para saber qué parte de cada uno se ve.
    cubierto = np.zeros((alto, ancho), np.int32)
    for numero, trazo in enumerate(trazos, 1):
        contornos = [
            (np.clip(np.rint(p), 0, (ancho - 1, alto - 1)).astype(np.int32), c)
            for p, c in trazo.contornos]
        if trazo.relleno is not None:
            rellenos = [p for p, _ in contornos]
            cv2.fillPoly(imagen, rellenos, trazo.relleno)
            cv2.fillPoly(cubierto, rellenos, numero)
        if trazo.color is not None:
            for puntos, cerrado in contornos:
                cv2.polylines(
                    imagen, [puntos], cerrado, trazo.color, max(1, round(trazo.grosor_px)))
        lineas += [
            linea for puntos, cerrado in contornos
            if (linea := _linea(trazo, puntos, cerrado)) is not None]
    originales = [linea.identificador for linea in lineas]
    lineas = identificadores_unicos(_con_exterior(lineas))
    por_original = {t.identificador: t.nombre for t in trazos if t.nombre}
    for linea, original in zip(lineas, originales):
        if original in por_original:
            nombres[linea.identificador] = por_original[original]
    lineas.sort(key=lambda li: tuple(min(p[eje] for p in li.puntos) for eje in (1, 0)))
    regiones, sin_trama = _regiones(trazos, cubierto)
    avisos = list(avisos)
    if sin_trama:
        avisos.append(MN_(
            "{n} color de relleno sin trama propuesta: hay más colores que tramas.",
            "{n} colores de relleno sin trama propuesta: hay más colores que tramas.", sin_trama))
    rotulos = {r.identificador: r for r in (_rotulo(t, origen, escala) for t in textos)}
    return Importacion(
        imagen, tuple(lineas), tuple(rotulos.values()), regiones, colocadas, tuple(avisos),
        nombres, mm_por_px)


def _linea(trazo: Trazo, puntos: np.ndarray, cerrada: bool) -> Linea | None:
    """Línea sin puntos seguidos repetidos; None si queda en un solo punto."""
    distintos = np.any(np.diff(puntos, axis=0, prepend=puntos[:1] - 1) != 0, axis=1)
    puntos = puntos[distintos]
    if cerrada and len(puntos) > 1 and (puntos[0] == puntos[-1]).all():
        puntos = puntos[:-1]
    if len(puntos) < 2:
        return None
    cerrada = cerrada and len(puntos) > 2
    color = np.array([trazo.color or trazo.relleno], np.uint8)
    gris = float(cv2.cvtColor(color.reshape(1, 1, 3), cv2.COLOR_BGR2GRAY)[0, 0])
    puntos = puntos.astype(np.int64)
    return Linea(
        trazo.identificador, tuple(map(tuple, puntos.tolist())), cerrada,
        longitud(puntos, cerrada), trazo.grosor_px, (255 - gris) / 255 * 100,
        color_dominante(color), orientacion(puntos, cerrada), True, trazo.capa)


def _con_exterior(lineas: list[Linea]) -> list[Linea]:
    """Marca como interiores las que están dentro de otra línea cerrada."""
    if not lineas:
        return lineas
    contornos = [np.array(linea.puntos, np.int32) for linea in lineas]
    minimos = np.array([c.min(axis=0) for c in contornos])
    maximos = np.array([c.max(axis=0) for c in contornos])
    cerradas = np.array([linea.cerrada for linea in lineas])
    marcadas = []
    for n, linea in enumerate(lineas):
        candidatas = cerradas & (minimos < minimos[n]).all(axis=1) & (maximos > maximos[n]).all(axis=1)
        punto = tuple(map(float, contornos[n][0]))
        interior = any(
            cv2.pointPolygonTest(contornos[m], punto, False) > 0
            for m in np.flatnonzero(candidatas))
        marcadas.append(replace(linea, exterior=not interior))
    return marcadas


def _rotulo(texto: Texto, origen: tuple[float, float], escala: float) -> Rotulo:
    x0, y0, x1, y1 = ((v - origen[n % 2]) * escala for n, v in enumerate(texto.caja))
    return Rotulo.crear(texto.texto, Rectangulo(
        round(x0), round(y0), max(1, round(x1 - x0)), max(1, round(y1 - y0))))


def _regiones(
    trazos: Sequence[Trazo], cubierto: np.ndarray
) -> tuple[tuple[EleccionRegion, ...], int]:
    """Una propuesta por relleno visible, con la misma trama para el mismo color.

    Devuelve también cuántos colores se quedan sin trama. Los rellenos blancos solo se proponen
    si tienen nombre.
    """
    tramas: dict[tuple[int, int, int], Trama | None] = {}
    libres = iter(ORDEN_AUTOMATICO)
    propuestas: dict[str, EleccionRegion] = {}
    for numero, trazo in enumerate(trazos, 1):
        cerrados = [p for p, cerrado in trazo.contornos if cerrado]
        if trazo.relleno is None or not cerrados or trazo.identificador in propuestas:
            continue
        todos = np.concatenate(cerrados)
        x0, y0 = np.maximum(np.floor(todos.min(axis=0)), 0).astype(int)
        x1, y1 = np.ceil(todos.max(axis=0)).astype(int) + 1
        visible = np.pad((cubierto[y0:y1, x0:x1] == numero).astype(np.uint8), 1)
        distancias = cv2.distanceTransform(visible, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        fila, columna = np.unravel_index(int(distancias.argmax()), distancias.shape)
        if distancias[fila, columna] <= 1:  # tapado por otros o sin superficie
            continue
        _, etiquetas = cv2.connectedComponents(visible, connectivity=4)
        area = float((etiquetas == etiquetas[fila, columna]).sum())
        trama = None
        if min(trazo.relleno) < _BLANCO:
            if trazo.relleno not in tramas:
                tramas[trazo.relleno] = next(libres, None)
            trama = tramas[trazo.relleno]
        if trama is not None or trazo.nombre:
            propuestas[trazo.identificador] = EleccionRegion(
                trazo.identificador, float(columna - 1 + x0), float(fila - 1 + y0), area,
                trazo.nombre, trama)
    return tuple(propuestas.values()), sum(t is None for t in tramas.values())
