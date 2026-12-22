"""Imágenes incrustadas en un SVG, colocadas con su transformación."""

from dataclasses import dataclass

import cv2
import numpy as np
import svgelements as se

from imabraille.nucleo.imagen import ImagenNoValida, decodificar_imagen
from imabraille.nucleo.importacion.modelo import ImagenIncrustada

# Con menos píxeles de lado no hay líneas que detectar.
_LADO_MIN_PX = 8


@dataclass(frozen=True, eq=False)
class Incrustada:
    """Imagen BGR y matriz de 2 × 3 que lleva sus píxeles a los del SVG."""

    identificador: str
    capa: str
    imagen: np.ndarray
    matriz: np.ndarray

    @property
    def caja(self) -> tuple[float, float, float, float]:
        alto, ancho = self.imagen.shape[:2]
        esquinas = self.matriz @ np.array(
            [(0, ancho, 0, ancho), (0, 0, alto, alto), (1, 1, 1, 1)], float)
        return (*esquinas.min(axis=1), *esquinas.max(axis=1))

    def colocar(
        self, origen: tuple[float, float], escala: float, tamano: tuple[int, int]
    ) -> ImagenIncrustada | None:
        """La imagen en su rectángulo del dibujo; None si es demasiado pequeña."""
        caja = (np.array(self.caja).reshape(2, 2) - origen) * escala
        x0, y0 = np.maximum(np.floor(caja[0]), 0).astype(int).tolist()
        x1, y1 = np.minimum(np.ceil(caja[1]), tamano).astype(int).tolist()
        if min(x1 - x0, y1 - y0) < _LADO_MIN_PX:
            return None
        matriz = self.matriz.copy()
        matriz[:, 2] -= origen
        matriz *= escala
        matriz[:, 2] -= (x0, y0)
        return ImagenIncrustada(
            self.identificador,
            cv2.warpAffine(
                self.imagen, matriz, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255)),
            x0, y0, self.capa)


def leer_incrustada(elemento: se.Image, identificador: str, capa: str) -> Incrustada | None:
    """La imagen, si va dentro del archivo y se puede leer. Nunca abre otros archivos."""
    if not elemento.data:
        return None
    try:
        imagen = decodificar_imagen(elemento.data, identificador)
    except ImagenNoValida:
        return None
    alto_px, ancho_px = imagen.shape[:2]
    ancho, alto = float(elemento.width or ancho_px), float(elemento.height or alto_px)
    escala_x, escala_y = ancho / ancho_px, alto / alto_px
    x, y = float(elemento.x or 0), float(elemento.y or 0)
    if elemento.values.get("preserveAspectRatio") != "none":  # entera y centrada
        escala_x = escala_y = min(escala_x, escala_y)
        x += (ancho - ancho_px * escala_x) / 2
        y += (alto - alto_px * escala_y) / 2
    t = elemento.transform
    externa = np.array([(t.a, t.c, t.e), (t.b, t.d, t.f)], float)
    interna = np.array([(escala_x, 0, x), (0, escala_y, y), (0, 0, 1)], float)
    return Incrustada(identificador, capa, imagen, externa @ interna)
