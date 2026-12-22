"""Avisos de los elementos de una gráfica que quedan demasiado juntos para el tacto."""

from collections.abc import Mapping, Sequence
from itertools import combinations

import cv2
import numpy as np

from imabraille.i18n import MN_, M_
from imabraille.nucleo.conversion import separaciones

from .simbolos import Posicion

MAX_RAMAS = 40  # con más, la curva se compara entera y no rama a rama
LARGO_CRUCE = 10  # si se tocan a lo largo de más puntos, no es un cruce


def avisos_curvas(
    curvas: Mapping[str, Sequence[list[Posicion]]], otros: dict[str, list[Posicion]],
    filas: int, columnas: int,
) -> list[str]:
    """Avisos de las ramas de las curvas entre sí y con los `otros` elementos, por su nombre."""
    recorridos: dict[str, list[Posicion]] = {}
    nombres = {nombre: nombre for nombre in otros}
    for nombre, ramas in curvas.items():
        if len(ramas) > MAX_RAMAS:
            ramas = [[p for rama in ramas for p in rama]]
        for i, rama in enumerate(ramas):
            recorridos[f"{nombre}, rama {i}"] = rama
            nombres[f"{nombre}, rama {i}"] = nombre
    zonas: dict[tuple[str, str], list[Posicion]] = {}
    for aviso in separaciones(recorridos | otros, filas, columnas):
        par = nombres[aviso.lineas[0]], nombres[aviso.lineas[1]]
        zonas.setdefault(par, []).append((aviso.fila, aviso.columna))
    mascaras = {i: _mascara(r, filas, columnas) for i, r in (recorridos | otros).items()}
    for uno, otro in combinations(mascaras, 2):
        sitios = pegados(mascaras[uno], mascaras[otro])
        if sitios:
            zonas.setdefault((nombres[uno], nombres[otro]), []).extend(sitios)
    avisos = [_texto(*par, donde) for par, donde in zonas.items()]
    for nombre in curvas:
        curva = np.zeros((filas, columnas), np.uint8)
        for identificador in recorridos:
            if nombres[identificador] == nombre:
                curva |= mascaras[identificador]
        macizos = np.argwhere(cv2.erode(curva, np.ones((3, 3), np.uint8), borderValue=0))
        if macizos.size:
            fila, columna = macizos[0]
            avisos.append(M_(
                "{curva} sube y baja tan deprisa que sus trazos se juntan cerca de la fila {fila}, "
                "columna {columna}. Pruebe con un rango de x menor.",
                curva=nombre, fila=fila + 1, columna=columna + 1).con_mayuscula())
    return avisos


def _texto(uno: str, otro: str, zonas: list[Posicion]) -> str:
    fila, columna = min(zonas, key=lambda z: (z[1], z[0]))
    lugar = {"fila": fila + 1, "columna": columna + 1}
    donde = M_("cerca de la fila {fila}, columna {columna}", **lugar)
    if len(zonas) > 1:
        donde = MN_(
            "cerca de la fila {fila}, columna {columna} y en otra zona",
            "cerca de la fila {fila}, columna {columna} y en {n} zonas más",
            len(zonas) - 1, **lugar)
    if uno == otro:
        return M_("Dos ramas de {curva} quedan demasiado juntas {donde}.", curva=uno, donde=donde)
    quienes = {"uno": uno, "otro": otro, "donde": donde}
    if otro.startswith("la "):
        aviso = M_("{uno} y {otro} quedan demasiado juntas {donde}.", **quienes)
    else:
        aviso = M_("{uno} y {otro} quedan demasiado juntos {donde}.", **quienes)
    return aviso.con_mayuscula()


def _mascara(recorrido: list[Posicion], filas: int, columnas: int) -> np.ndarray:
    mascara = np.zeros((filas, columnas), np.uint8)
    for punto in recorrido:
        mascara[punto] = 1
    return mascara


def pegados(a: np.ndarray, b: np.ndarray) -> list[Posicion]:
    """Primer punto de cada zona donde los dos elementos se tocan sin cruzarse."""
    juntos = a & cv2.dilate(b, np.ones((3, 3), np.uint8))
    cantidad, etiquetas, datos, _ = cv2.connectedComponentsWithStats(juntos, connectivity=8)
    largos = datos[:, [cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT]].max(axis=1)
    return [
        tuple(map(int, np.argwhere(etiquetas == i)[0]))
        for i in range(1, cantidad) if largos[i] > LARGO_CRUCE
    ]


def vecinos(p: Posicion) -> list[Posicion]:
    """El punto y los 8 que lo rodean."""
    return [(p[0] + i, p[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]


def cerca(mascara: np.ndarray, p: Posicion, radio: int) -> bool:
    """Si hay algo a `radio` puntos o menos."""
    fila, columna = p
    return bool(mascara[
        max(fila - radio, 0):fila + radio + 1, max(columna - radio, 0):columna + radio + 1
    ].any())
