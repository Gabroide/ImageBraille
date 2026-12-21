"""Paso de una máscara binaria a polilíneas en píxeles.

Modo trazos: esqueleto, división en cruces y extremos, poda de ramitas y
unión de las ramas que siguen la misma dirección en cada cruce.
Modo bordes: contornos del umbral con jerarquía (exterior o interior).
"""

import math
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
from skimage.morphology import skeletonize

from imabraille.nucleo.cancelacion import Comprobar, seguir

# Coseno máximo entre dos ramas para considerarlas la misma línea (unos 130°).
COSENO_CONTINUACION = -0.65
# Píxeles que se miran en cada rama para saber su dirección en un cruce.
PASOS_DIRECCION = 8


class ModoDeteccion(Enum):
    """Cómo se sacan las líneas de la imagen."""

    TRAZOS = "trazos"
    BORDES = "bordes"
    BORDES_CANNY = "bordes_canny"


@dataclass(frozen=True)
class Polilinea:
    """Puntos (x, y) en píxeles, en orden, y si la línea es exterior."""

    puntos: np.ndarray
    cerrada: bool
    exterior: bool


def trazar_bordes(mascara: np.ndarray) -> list[Polilinea]:
    """Contornos de la máscara; exterior es el que no está dentro de otro."""
    contornos, jerarquia = cv2.findContours(mascara, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    lineas = []
    for indice, contorno in enumerate(contornos):
        if len(contorno) < 2:
            continue
        exterior = bool(jerarquia[0][indice][3] == -1)
        lineas.append(Polilinea(contorno.reshape(-1, 2), True, exterior))
    return lineas


def trazar_trazos(
    mascara: np.ndarray, distancias: np.ndarray, comprobar: Comprobar = seguir
) -> list[Polilinea]:
    """Línea central de cada trazo. `distancias` es la transformada de la máscara."""
    esqueleto = np.pad(skeletonize(mascara > 0), 1).astype(np.uint8)
    ancho = esqueleto.shape[1]
    vecinos = cv2.filter2D(esqueleto, -1, np.ones((3, 3), np.float32),
                           borderType=cv2.BORDER_CONSTANT) - 1
    grafo = _Grafo(esqueleto, vecinos, ancho, comprobar)
    radio = np.pad(distancias, 1).ravel()
    grafo.podar(radio)
    cadenas = grafo.encadenar()
    etiquetas, superiores = _componentes_exteriores(np.pad(mascara, 1))
    lineas = []
    for pixeles, cerrada in cadenas:
        comprobar()
        flat = np.array([p for i, p in enumerate(pixeles) if i == 0 or p != pixeles[i - 1]])
        if cerrada and len(flat) > 1 and flat[-1] == flat[0]:
            flat = flat[:-1]
        if len(flat) < 2:
            continue
        puntos = np.stack([flat % ancho - 1, flat // ancho - 1], axis=1)
        lineas.append(Polilinea(puntos, cerrada, int(etiquetas[flat[0]]) in superiores))
    return lineas


def _componentes_exteriores(mascara: np.ndarray) -> tuple[np.ndarray, set[int]]:
    """Etiquetas planas de las piezas y las que no están encerradas por otra."""
    etiquetas = cv2.connectedComponents(mascara, connectivity=8)[1]
    contornos, jerarquia = cv2.findContours(mascara, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    superiores = set()
    for indice, contorno in enumerate(contornos):
        if jerarquia[0][indice][3] == -1:
            x, y = contorno[0][0]
            superiores.add(int(etiquetas[y, x]))
    return etiquetas.ravel(), superiores


class _Grafo:
    """Grafo del esqueleto: nudos (extremos o cruces) y aristas de píxeles.

    Los píxeles se guardan como índices planos de la imagen con borde.
    """

    def __init__(
        self, esqueleto: np.ndarray, vecinos: np.ndarray, ancho: int, comprobar: Comprobar
    ) -> None:
        self.ancho = ancho
        self._comprobar = comprobar
        self.desplazamientos = (-ancho - 1, -ancho, -ancho + 1, -1, 1, ancho - 1, ancho, ancho + 1)
        self.piel = esqueleto.ravel().tobytes()
        grado = (vecinos * esqueleto).ravel()
        es_nudo = (esqueleto > 0) & (vecinos != 2)
        etiquetas = cv2.connectedComponents(es_nudo.astype(np.uint8), connectivity=8)[1].ravel()
        indices = np.flatnonzero(es_nudo)
        self.nudo = dict(zip(indices.tolist(), etiquetas[indices].tolist()))
        self.aristas: list[list[int]] = []
        visitados: set[int] = set()
        self._trazar_aristas(visitados)
        self.anillos = self._trazar_anillos(np.flatnonzero(grado == 2).tolist(), visitados)

    def _vecinos(self, p: int) -> list[int]:
        return [p + d for d in self.desplazamientos if self.piel[p + d]]

    def _trazar_aristas(self, visitados: set[int]) -> None:
        pares: set[tuple[int, int]] = set()
        for p in self.nudo:
            self._comprobar()
            for q in self._vecinos(p):
                if q in self.nudo:
                    if self.nudo[q] != self.nudo[p] and (q, p) not in pares:
                        pares.add((p, q))
                        self.aristas.append([p, q])
                elif q not in visitados:
                    self.aristas.append(self._recorrer(p, q, visitados))

    def _recorrer(self, inicio: int, p: int, visitados: set[int]) -> list[int]:
        """Sigue píxeles de grado 2 desde `inicio` hasta llegar a un nudo."""
        piel, nudo, desplazamientos = self.piel, self.nudo, self.desplazamientos
        camino, anterior = [inicio, p], inicio
        visitados.add(p)
        while p not in nudo:
            siguiente = [p + d for d in desplazamientos if piel[p + d] and p + d != anterior]
            if not siguiente or (siguiente[0] in visitados and siguiente[0] not in nudo):
                break
            anterior, p = p, siguiente[0]
            camino.append(p)
            if p not in nudo:
                visitados.add(p)
        return camino

    def _trazar_anillos(self, grado_dos: list[int], visitados: set[int]) -> list[list[int]]:
        """Ciclos sin nudos (círculos, rectángulos de esquinas limpias)."""
        anillos = []
        for p in grado_dos:
            if p in visitados:
                continue
            self._comprobar()
            visitados.add(p)
            anillo, anterior = [p], p
            actual = self._vecinos(p)[0]
            while actual != p and actual not in visitados:
                visitados.add(actual)
                anillo.append(actual)
                siguiente = [q for q in self._vecinos(actual) if q != anterior]
                anterior, actual = actual, siguiente[0]
            if len(anillo) >= 3:
                anillos.append(anillo)
        return anillos

    def _extremos(self) -> dict[int, list[tuple[int, int]]]:
        """Para cada nudo, los extremos de arista (arista, 0 o 1) que llegan a él."""
        llegadas: dict[int, list[tuple[int, int]]] = {}
        for indice, arista in enumerate(self.aristas):
            if arista is not None:
                llegadas.setdefault(self.nudo[arista[0]], []).append((indice, 0))
                llegadas.setdefault(self.nudo[arista[-1]], []).append((indice, 1))
        return llegadas

    def podar(self, radio: np.ndarray) -> None:
        """Quita las ramitas más cortas que el grosor local del cruce del que salen."""
        llegadas = self._extremos()
        for extremos in llegadas.values():
            if len(extremos) < 3:
                continue
            ramitas = []
            for indice, lado in extremos:
                arista = self.aristas[indice]
                otro = self.nudo[arista[-1 if lado == 0 else 0]]
                bucle = otro == self.nudo[arista[0 if lado == 0 else -1]]
                if bucle or len(llegadas[otro]) == 1:
                    limite = 2 * float(radio[arista[0 if lado == 0 else -1]])
                    if len(arista) < limite:
                        ramitas.append(indice)
            mas_larga = max((i for i, _ in extremos), key=lambda i: len(self.aristas[i]))
            for indice in ramitas:
                if indice != mas_larga:
                    self.aristas[indice] = None

    def _direccion(self, indice: int, lado: int) -> tuple[float, float]:
        arista = self.aristas[indice] if lado == 0 else self.aristas[indice][::-1]
        fila_a, columna_a = divmod(arista[0], self.ancho)
        fila_b, columna_b = divmod(arista[min(len(arista) - 1, PASOS_DIRECCION)], self.ancho)
        norma = math.hypot(fila_b - fila_a, columna_b - columna_a) or 1.0
        return (fila_b - fila_a) / norma, (columna_b - columna_a) / norma

    def _emparejar(self) -> dict[tuple[int, int], tuple[int, int]]:
        """En cada cruce, une las ramas que siguen la misma dirección."""
        enlaces: dict[tuple[int, int], tuple[int, int]] = {}
        for extremos in self._extremos().values():
            if len(extremos) < 2:
                continue
            direcciones = [self._direccion(i, lado) for i, lado in extremos]
            pares = sorted(
                (direcciones[a][0] * direcciones[b][0] + direcciones[a][1] * direcciones[b][1], a, b)
                for a in range(len(extremos)) for b in range(a + 1, len(extremos))
            )
            libres = set(range(len(extremos)))
            for coseno, a, b in pares:
                if a in libres and b in libres and (len(extremos) == 2 or coseno < COSENO_CONTINUACION):
                    enlaces[extremos[a]] = extremos[b]
                    enlaces[extremos[b]] = extremos[a]
                    libres -= {a, b}
        return enlaces

    def encadenar(self) -> list[tuple[list[int], bool]]:
        """Une las aristas en líneas; devuelve (píxeles, cerrada)."""
        enlaces = self._emparejar()
        usadas: set[int] = set()
        cadenas = []
        vivas = [i for i, a in enumerate(self.aristas) if a is not None]
        inicios = [(i, lado) for i in vivas for lado in (0, 1) if (i, lado) not in enlaces]
        for inicio in inicios + [(i, 0) for i in vivas]:
            if inicio[0] in usadas:
                continue
            pixeles, cerrada = self._seguir(inicio, enlaces, usadas)
            cadenas.append((pixeles, cerrada))
        cadenas.extend((anillo, True) for anillo in self.anillos)
        return [(p, c) for p, c in cadenas if len(p) >= 2]

    def _seguir(self, inicio: tuple[int, int], enlaces: dict, usadas: set[int]) -> tuple[list[int], bool]:
        pixeles: list[int] = []
        indice, lado = inicio
        while True:
            usadas.add(indice)
            arista = self.aristas[indice]
            pixeles.extend(arista if lado == 0 else arista[::-1])
            salida = (indice, 1 - lado)
            if salida not in enlaces:
                return pixeles, False
            indice, lado = enlaces[salida]
            if (indice, lado) == inicio:
                return pixeles, True
            if indice in usadas:
                return pixeles, False
