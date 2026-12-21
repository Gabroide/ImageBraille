"""Regiones de una imagen: las zonas que encierran sus líneas."""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, replace

import cv2
import numpy as np

from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.linea import Linea
from imabraille.nucleo.regiones.modelo import EleccionRegion, Poligono, Region
from imabraille.nucleo.rotulos.modelo import Rotulo

# Grosor, en píxeles, con el que se dibujan las líneas: cierra los huecos de los cruces.
GROSOR_CIERRE = 3
# Una región es la misma aunque su área cambie, como mucho, en esta proporción.
CAMBIO_AREA_MAX = 2.0
# Píxeles por mm al buscar el punto más interior de una región.
PIXELES_MM = 2


@dataclass(frozen=True)
class _Zona:
    """Región encontrada, con su etiqueta en la imagen y su área en píxeles."""

    region: Region
    etiqueta: int
    area: float


def detectar_regiones(
    lineas: Iterable[Linea], encaje: Encaje, ancho: int, alto: int, ancho_min_mm: float,
    elecciones: Iterable[EleccionRegion] = (), rotulos: Iterable[Rotulo] = (),
) -> tuple[Region, ...]:
    """Regiones en orden de lectura, con el nombre y la trama elegidos para cada una.

    También cuenta la zona que cierran entre varias líneas, como dos países con una frontera
    común. Una figura dentro de otra es un hueco de la exterior y una región propia. Se
    descartan las que en ninguna parte llegan a `ancho_min_mm`, como el interior de un trazo.
    """
    paredes = np.zeros((alto + 2, ancho + 2), np.uint8)
    for linea in lineas:
        puntos = np.array(linea.puntos, np.int32).reshape(-1, 1, 2) + 1
        cv2.polylines(paredes, [puntos], linea.cerrada, 1, GROSOR_CIERRE)
    _, etiquetas, medidas, _ = cv2.connectedComponentsWithStats(1 - paredes, connectivity=4)
    fuera = set(np.concatenate(
        [etiquetas[0], etiquetas[-1], etiquetas[:, 0], etiquetas[:, -1]]).tolist())
    ancho_min = ancho_min_mm / encaje.mm_por_px
    zonas = []
    for etiqueta in np.flatnonzero(medidas[:, cv2.CC_STAT_AREA] >= ancho_min ** 2 / 2).tolist():
        if etiqueta in fuera or etiqueta == 0:
            continue
        region = _region(etiquetas, etiqueta, medidas[etiqueta], encaje, ancho_min)
        if region is not None:
            zonas.append(
                _Zona(region, etiqueta, float(medidas[etiqueta, cv2.CC_STAT_AREA])))
    zonas.sort(key=lambda z: min((y, x) for x, y in z.region.exterior))
    nombres = _nombres(etiquetas, rotulos)
    elegidas = _repartir(zonas, etiquetas, tuple(elecciones))
    regiones = []
    for zona in zonas:
        region = replace(zona.region, nombre=nombres.get(zona.etiqueta, ""))
        eleccion = elegidas.get(zona.etiqueta)
        if eleccion is not None:
            region = replace(
                region, identificador=eleccion.identificador, trama=eleccion.trama,
                nombre=eleccion.nombre or region.nombre)
        regiones.append(region)
    return tuple(regiones)


def _region(
    etiquetas: np.ndarray, etiqueta: int, medidas: np.ndarray, encaje: Encaje, ancho_min: float
) -> Region | None:
    """Polígonos de una zona; None si es demasiado estrecha."""
    x, y, ancho, alto = (int(v) for v in medidas[:4])
    # Con un píxel alrededor, que siempre existe: la zona no toca el borde.
    mascara = (etiquetas[y - 1:y + alto + 1, x - 1:x + ancho + 1] == etiqueta).astype(np.uint8)
    if 2 * cv2.distanceTransform(mascara, cv2.DIST_L2, cv2.DIST_MASK_PRECISE).max() < ancho_min:
        return None
    # La máscara empieza en (x - 1, y - 1) y la imagen, en (1, 1).
    origen = np.array([x - 2, y - 2])
    # El exterior se lleva hasta el centro de la línea, que se dibujó más gruesa.
    crecida = cv2.dilate(mascara, np.ones((3, 3), np.uint8))
    contornos, _ = cv2.findContours(crecida, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    exterior = contornos[0].reshape(-1, 2) + origen
    interiores, jerarquia = cv2.findContours(mascara, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    huecos = tuple(
        _en_mm(contorno.reshape(-1, 2) + origen, encaje)
        for contorno, (_, _, _, padre) in zip(interiores, jerarquia[0]) if padre != -1)
    huella = hashlib.blake2b(exterior.astype(np.int32).tobytes(), digest_size=5).hexdigest()
    return Region(huella, _en_mm(exterior, encaje), huecos)


def _en_mm(puntos: np.ndarray, encaje: Encaje) -> Poligono:
    return tuple(encaje.a_mm(x, y) for x, y in puntos.tolist())


def _etiqueta_en(etiquetas: np.ndarray, x: float, y: float) -> int:
    """Zona del píxel de la imagen; 0, la de las líneas, si cae fuera."""
    fila, columna = int(y) + 1, int(x) + 1
    alto, ancho = etiquetas.shape
    return int(etiquetas[fila, columna]) if 0 <= fila < alto and 0 <= columna < ancho else 0


def _nombres(etiquetas: np.ndarray, rotulos: Iterable[Rotulo]) -> dict[int, str]:
    """Texto del rótulo que cae en cada zona; si hay varios, el de letra más grande."""
    nombres: dict[int, str] = {}
    for rotulo in sorted(rotulos, key=lambda r: -r.rectangulo.alto):
        nombres.setdefault(_etiqueta_en(etiquetas, *rotulo.rectangulo.centro), rotulo.texto)
    return nombres


def _repartir(
    zonas: list[_Zona], etiquetas: np.ndarray, elecciones: tuple[EleccionRegion, ...]
) -> dict[int, EleccionRegion]:
    """Elección de cada zona: por su identificador o, si no, por su posición y su área."""
    por_identificador = {e.identificador: e for e in elecciones}
    elegidas = {
        z.etiqueta: por_identificador[z.region.identificador]
        for z in zonas if z.region.identificador in por_identificador}
    usadas = {e.identificador for e in elegidas.values()}
    areas = {z.etiqueta: z.area for z in zonas}
    for eleccion in elecciones:
        etiqueta = _etiqueta_en(etiquetas, eleccion.x, eleccion.y)
        if eleccion.identificador in usadas or etiqueta in elegidas or etiqueta not in areas:
            continue
        proporcion = areas[etiqueta] / eleccion.area
        if 1 / CAMBIO_AREA_MAX <= proporcion <= CAMBIO_AREA_MAX:
            elegidas[etiqueta] = eleccion
    return elegidas


def recordar_region(region: Region, encaje: Encaje) -> EleccionRegion:
    """Elección vacía que permite volver a encontrar la región en la imagen."""
    x0, y0 = np.min(region.exterior, axis=0) - 1
    ancho, alto = np.ceil((np.max(region.exterior, axis=0) - (x0, y0) + 1) * PIXELES_MM)
    mascara = np.zeros((int(alto), int(ancho)), np.uint8)
    for valor, poligono in ((1, region.exterior), *((0, h) for h in region.huecos)):
        puntos = np.rint((np.array(poligono) - (x0, y0)) * PIXELES_MM).astype(np.int32)
        cv2.fillPoly(mascara, [puntos], valor)
    distancias = cv2.distanceTransform(mascara, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    fila, columna = np.unravel_index(int(distancias.argmax()), distancias.shape)
    x, y = encaje.a_px(float(columna) / PIXELES_MM + x0, float(fila) / PIXELES_MM + y0)
    return EleccionRegion(
        region.identificador, float(x), float(y), region.area_cm2 * 100 / encaje.mm_por_px ** 2)
