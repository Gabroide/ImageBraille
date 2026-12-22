"""Carga de imágenes y encaje en la página.

La imagen se devuelve en BGR de 8 bits, con fondo blanco donde había
transparencia y con el lado mayor limitado a LADO_MAX_PX.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.pagina import Pagina

LADO_MAX_PX = 2000
EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")


class ImagenNoValida(ValueError):
    """El archivo no existe o no es una imagen que se pueda leer."""


def cargar(ruta: str | Path) -> np.ndarray:
    """Lee una imagen (admite tildes y espacios en la ruta) y la deja lista.

    Aplica la orientación EXIF salvo en imágenes con transparencia, que se
    componen sobre blanco. Reduce la imagen si el lado mayor pasa de LADO_MAX_PX.
    """
    return decodificar_imagen(leer_archivo(ruta), ruta)


def leer_archivo(ruta: str | Path) -> bytes:
    """Contenido del archivo. Lanza `ImagenNoValida` con la causa si no se puede leer."""
    try:
        return Path(ruta).read_bytes()
    except OSError as error:
        raise ImagenNoValida(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error


def codificar_png(imagen: np.ndarray) -> bytes:
    """Imagen BGR como archivo PNG."""
    return cv2.imencode(".png", imagen)[1].tobytes()


def decodificar_imagen(contenido: bytes, nombre: str | Path) -> np.ndarray:
    """Como `cargar`, con los bytes del archivo; `nombre` solo se usa en los mensajes."""
    datos = np.frombuffer(contenido, dtype=np.uint8)
    try:
        original = cv2.imdecode(datos, cv2.IMREAD_UNCHANGED) if datos.size else None
    except cv2.error as error:
        raise ImagenNoValida(M_(
            "No se puede abrir «{nombre}»: está dañada o es demasiado grande. "
            "Pruebe a guardarla más pequeña con otro programa.", nombre=nombre)) from error
    if original is None:
        raise ImagenNoValida(M_(
            "«{nombre}» no es una imagen reconocible. Use PNG, JPG, BMP, TIFF o WebP.",
            nombre=nombre))
    if original.ndim == 3 and original.shape[2] == 4:
        imagen = _sobre_blanco(original)
    else:
        # IMREAD_COLOR aplica la orientación EXIF y pasa a 8 bits.
        imagen = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    return _limitar(imagen)


def _sobre_blanco(bgra: np.ndarray) -> np.ndarray:
    """Compone una imagen BGRA sobre fondo blanco y devuelve BGR de 8 bits."""
    maximo = float(np.iinfo(bgra.dtype).max) if bgra.dtype.kind in "ui" else 1.0
    valores = bgra.astype(np.float64) / maximo
    alfa = valores[:, :, 3:4]
    bgr = valores[:, :, :3] * alfa + (1.0 - alfa)
    return np.clip(np.rint(bgr * 255), 0, 255).astype(np.uint8)


def _limitar(imagen: np.ndarray) -> np.ndarray:
    """Reduce la imagen para que su lado mayor no pase de LADO_MAX_PX."""
    alto, ancho = imagen.shape[:2]
    lado = max(alto, ancho)
    if lado <= LADO_MAX_PX:
        return imagen
    factor = LADO_MAX_PX / lado
    tamano = (max(1, round(ancho * factor)), max(1, round(alto * factor)))
    return cv2.resize(imagen, tamano, interpolation=cv2.INTER_AREA)


@dataclass(frozen=True)
class Encaje:
    """Cómo se coloca la imagen en la malla: escala y desplazamiento en mm.

    Los mm se miden como en la malla: desde el primer punto, x a la derecha
    e y hacia abajo. El píxel (0, 0) es la esquina superior izquierda.
    """

    mm_por_px: float
    desplazamiento_x_mm: float
    desplazamiento_y_mm: float

    def a_mm(self, x_px: float, y_px: float) -> tuple[float, float]:
        """Convierte una posición en píxeles a mm de la malla."""
        return (
            self.desplazamiento_x_mm + x_px * self.mm_por_px,
            self.desplazamiento_y_mm + y_px * self.mm_por_px,
        )

    def a_px(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        """Convierte una posición en mm de la malla a píxeles."""
        return (
            (x_mm - self.desplazamiento_x_mm) / self.mm_por_px,
            (y_mm - self.desplazamiento_y_mm) / self.mm_por_px,
        )


def encajar(ancho_px: int, alto_px: int, pagina: Pagina) -> Encaje:
    """Escala la imagen para que quepa entera en la malla, sin deformar y centrada."""
    if ancho_px <= 0 or alto_px <= 0:
        raise ValueError(M_("La imagen debe tener al menos un píxel de ancho y de alto."))
    ancho_mm = (pagina.columnas - 1) * pagina.distancia_mm
    alto_mm = (pagina.filas - 1) * pagina.distancia_mm
    escala = min(ancho_mm / ancho_px, alto_mm / alto_px)
    return Encaje(
        mm_por_px=escala,
        desplazamiento_x_mm=(ancho_mm - ancho_px * escala) / 2,
        desplazamiento_y_mm=(alto_mm - alto_px * escala) / 2,
    )
