"""Ángulo con el que se separan dos líneas que se tocan, medido en los puntos de la malla."""

from itertools import product

import cv2
import numpy as np

# Largo, en puntos, del trozo de cada línea que se mide al salir del contacto.
ALCANCE = 12
# Un trozo más corto no tiene una dirección clara.
RAMA_MIN = 5
_VECINOS = np.ones((3, 3), np.uint8)


def juntas(
    uno: set[tuple[int, int]], otro: set[tuple[int, int]]
) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
    """Máscaras de dos líneas donde pueden tocarse, y la esquina del trozo de malla que cubren."""
    a, b = np.array(list(uno)), np.array(list(otro))
    desde = np.maximum(a.min(axis=0), b.min(axis=0)) - ALCANCE - 2
    hasta = np.minimum(a.max(axis=0), b.max(axis=0)) + ALCANCE + 2
    mascaras = []
    for puntos in (a, b):
        mascara = np.zeros(hasta - desde + 1, np.uint8)
        dentro = puntos[((puntos >= desde) & (puntos <= hasta)).all(axis=1)] - desde
        mascara[tuple(dentro.T)] = 1
        mascaras.append(mascara)
    return *mascaras, (int(desde[0]), int(desde[1]))


def angulos_de_union(a: np.ndarray, b: np.ndarray) -> list[tuple[float, np.ndarray]]:
    """Menor ángulo en grados de cada contacto, y sus puntos. Son máscaras de 0 y 1."""
    contacto = (a & cv2.dilate(b, _VECINOS)) | (b & cv2.dilate(a, _VECINOS))
    cantidad, etiquetas = cv2.connectedComponents(contacto, connectivity=8)
    angulos = []
    for numero in range(1, cantidad):
        zona = (etiquetas == numero).astype(np.uint8)
        pares = list(product(*(_direcciones(m & (1 - contacto), zona) for m in (a, b))))
        if pares:
            mayor = max(float(uno @ otro) for uno, otro in pares)
            angulos.append((float(np.degrees(np.arccos(min(mayor, 1.0)))), np.argwhere(zona)))
    return angulos


def _direcciones(linea: np.ndarray, zona: np.ndarray) -> list[np.ndarray]:
    """Vector unitario de cada rama de la línea que sale del contacto, alejándose de él."""
    # Se avanza punto a punto: por cercanía entraría también lo que vuelve tras una esquina.
    pasos = np.zeros_like(linea)  # en qué paso se llega a cada punto
    frente, resto = zona, linea
    for _ in range(ALCANCE):
        pasos += resto
        frente = cv2.bitwise_and(cv2.dilate(frente, _VECINOS), resto)
        if not cv2.countNonZero(frente):
            break
        resto = resto - frente
    cantidad, etiquetas = cv2.connectedComponents(linea - resto, connectivity=8)
    direcciones = []
    for numero in range(1, cantidad):
        puntos = np.argwhere(etiquetas == numero)
        orden = pasos[etiquetas == numero]
        if orden.max() < RAMA_MIN:
            continue
        # De la mitad cercana a la lejana: así el redondeo de cada punto importa menos.
        cerca = orden <= orden.max() / 2
        direccion = puntos[~cerca].mean(axis=0) - puntos[cerca].mean(axis=0)
        largo = np.hypot(*direccion)
        if largo:
            direcciones.append(direccion / largo)
    return direcciones
