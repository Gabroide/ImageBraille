"""Preproceso de la imagen: gris, ruido, inversión, umbral y bordes.

Las imágenes de salida son de 8 bits con 255 en el trazo y 0 en el fondo.
"""

from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np

from imabraille.i18n import M_


class Umbral(Enum):
    """Método para separar el trazo del fondo."""

    OTSU = "otsu"
    ADAPTATIVO = "adaptativo"
    MANUAL = "manual"


@dataclass(frozen=True)
class OpcionesPreproceso:
    """Parámetros del preproceso. `invertir` None decide según el fondo."""

    suavizado_px: int = 3
    invertir: bool | None = None
    umbral: Umbral = Umbral.OTSU
    umbral_manual: int = 128
    bloque_adaptativo_px: int = 31
    constante_adaptativa: int = 10
    canny_bajo: int = 50
    canny_alto: int = 150

    def __post_init__(self) -> None:
        if self.suavizado_px != 0 and (self.suavizado_px < 3 or self.suavizado_px % 2 == 0):
            raise ValueError(M_("El suavizado debe ser 0 o un número impar desde 3."))
        if not 0 <= self.umbral_manual <= 255:
            raise ValueError(M_("El umbral manual debe estar entre 0 y 255."))
        if self.bloque_adaptativo_px < 3 or self.bloque_adaptativo_px % 2 == 0:
            raise ValueError(M_("El bloque adaptativo debe ser un número impar desde 3."))
        if not 0 <= self.canny_bajo <= self.canny_alto:
            raise ValueError(M_("Los umbrales de Canny deben cumplir 0 ≤ bajo ≤ alto."))


@dataclass(frozen=True)
class ResultadoPreproceso:
    """Gris suavizado con fondo claro, trazo binario y bordes de Canny."""

    gris: np.ndarray
    binaria: np.ndarray
    bordes: np.ndarray
    invertida: bool


def fondo_oscuro(gris: np.ndarray) -> bool:
    """Indica si la mayor parte de la imagen es oscura (mediana menor de 128)."""
    return float(np.median(gris)) < 128


def preprocesar(
    imagen: np.ndarray, opciones: OpcionesPreproceso = OpcionesPreproceso()
) -> ResultadoPreproceso:
    """Aplica el preproceso a una imagen BGR o gris de 8 bits."""
    gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY) if imagen.ndim == 3 else imagen.copy()
    if opciones.suavizado_px:
        gris = cv2.medianBlur(gris, opciones.suavizado_px)
    invertir = fondo_oscuro(gris) if opciones.invertir is None else opciones.invertir
    if invertir:
        gris = cv2.bitwise_not(gris)
    return ResultadoPreproceso(
        gris=gris,
        binaria=_umbralizar(gris, opciones),
        bordes=cv2.Canny(gris, opciones.canny_bajo, opciones.canny_alto),
        invertida=invertir,
    )


def _umbralizar(gris: np.ndarray, opciones: OpcionesPreproceso) -> np.ndarray:
    """Marca con 255 los píxeles oscuros (trazo) según el método elegido."""
    if opciones.umbral is Umbral.OTSU:
        _, binaria = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        return binaria
    if opciones.umbral is Umbral.ADAPTATIVO:
        return cv2.adaptiveThreshold(
            gris,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            opciones.bloque_adaptativo_px,
            opciones.constante_adaptativa,
        )
    return np.where(gris < opciones.umbral_manual, 255, 0).astype(np.uint8)
