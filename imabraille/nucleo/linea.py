"""Líneas detectadas en la imagen y sus atributos para los filtros."""

import hashlib
from dataclasses import dataclass, replace
from enum import Enum

import cv2
import numpy as np

from imabraille.i18n import N_
from imabraille.nucleo.cancelacion import Comprobar, seguir
from imabraille.nucleo.preproceso import ResultadoPreproceso
from imabraille.nucleo.trazado import ModoDeteccion, Polilinea, trazar_bordes, trazar_trazos

# Radio máximo, en píxeles, para buscar el grosor de un contorno.
RADIO_GROSOR_MAX = 25
# Saturación y brillo mínimos (0–255) para que una línea tenga color.
SATURACION_MIN = 80
BRILLO_MIN = 60


class Orientacion(Enum):
    HORIZONTAL = N_("horizontal")
    VERTICAL = N_("vertical")
    DIAGONAL = N_("diagonal")
    CURVA = N_("curva")


class Color(Enum):
    NEGRO_GRIS = N_("negro o gris")
    ROJO = N_("rojo")
    VERDE = N_("verde")
    AZUL = N_("azul")
    AMARILLO = N_("amarillo")
    OTROS = N_("otros")


@dataclass(frozen=True)
class Linea:
    """Una línea de la imagen. Puntos (x, y) en píxeles; contraste de 0 a 100.

    `capa` es la del dibujo vectorial del que sale; vacía si no tiene.
    """

    identificador: str
    puntos: tuple[tuple[int, int], ...]
    cerrada: bool
    longitud_px: float
    grosor_px: float
    contraste: float
    color: Color
    orientacion: Orientacion
    exterior: bool
    capa: str = ""


def detectar_lineas(
    imagen: np.ndarray, preproceso: ResultadoPreproceso, modo: ModoDeteccion,
    comprobar: Comprobar = seguir,
) -> list[Linea]:
    """Detecta las líneas de la imagen (BGR o gris) ya preprocesada.

    `comprobar` se llama a menudo y puede lanzar `Cancelado`.
    """
    binaria = preproceso.binaria
    distancias = cv2.distanceTransform(binaria, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    if modo is ModoDeteccion.TRAZOS:
        polilineas = trazar_trazos(binaria, distancias, comprobar)
    elif modo is ModoDeteccion.BORDES:
        polilineas = trazar_bordes(binaria)
    else:
        canny = preproceso.bordes
        polilineas = trazar_trazos(
            canny, cv2.distanceTransform(canny, cv2.DIST_L2, 3), comprobar)
    if modo is not ModoDeteccion.TRAZOS:
        radio = min(RADIO_GROSOR_MAX, int(np.ceil(distancias.max())))
        distancias = cv2.dilate(distancias, np.ones((2 * radio + 1, 2 * radio + 1), np.uint8))
    claro = preproceso.gris[binaria == 0]
    fondo = float(np.median(claro)) if claro.size else 255.0
    oscuro = cv2.erode(preproceso.gris, np.ones((3, 3), np.uint8))
    polilineas.sort(key=lambda p: (int(p.puntos[:, 1].min()), int(p.puntos[:, 0].min())))
    lineas = []
    for polilinea in polilineas:
        comprobar()
        lineas.append(_medir(polilinea, imagen, oscuro, fondo, distancias, modo))
    return identificadores_unicos(lineas)


def _medir(
    polilinea: Polilinea,
    imagen: np.ndarray,
    oscuro: np.ndarray,
    fondo: float,
    distancias: np.ndarray,
    modo: ModoDeteccion,
) -> Linea:
    puntos = polilinea.puntos.astype(np.int64)
    xs, ys = puntos[:, 0], puntos[:, 1]
    contraste = (fondo - float(np.median(oscuro[ys, xs]))) / 255 * 100
    tupla = tuple(map(tuple, puntos.tolist()))
    return Linea(
        identificador=_huella(modo, puntos),
        puntos=tupla,
        cerrada=polilinea.cerrada,
        longitud_px=longitud(puntos, polilinea.cerrada),
        grosor_px=max(1.0, 2 * float(np.median(distancias[ys, xs])) - 1),
        contraste=float(np.clip(contraste, 0, 100)),
        color=color_dominante(imagen[ys, xs]),
        orientacion=orientacion(puntos, polilinea.cerrada),
        exterior=polilinea.exterior,
    )


def longitud(puntos: np.ndarray, cerrada: bool) -> float:
    """Suma de los tramos, con el de cierre si la línea es cerrada."""
    tramos = np.diff(puntos, axis=0, append=puntos[:1]) if cerrada else np.diff(puntos, axis=0)
    return float(np.hypot(tramos[:, 0], tramos[:, 1]).sum())


def orientacion(puntos: np.ndarray, cerrada: bool) -> Orientacion:
    """Recta si ningún punto se aparta de la cuerda más de 2 px o del 3 % de su largo."""
    if cerrada or len(puntos) < 2:
        return Orientacion.CURVA
    inicio, fin = puntos[0].astype(float), puntos[-1].astype(float)
    cuerda = fin - inicio
    largo = float(np.hypot(*cuerda))
    if largo == 0:
        return Orientacion.CURVA
    desvio = np.abs(cuerda[0] * (puntos[:, 1] - inicio[1]) - cuerda[1] * (puntos[:, 0] - inicio[0])) / largo
    if desvio.max() > max(2.0, 0.03 * largo):
        return Orientacion.CURVA
    angulo = np.degrees(np.arctan2(abs(cuerda[1]), abs(cuerda[0])))
    if angulo < 22.5:
        return Orientacion.HORIZONTAL
    if angulo > 67.5:
        return Orientacion.VERTICAL
    return Orientacion.DIAGONAL


def color_dominante(pixeles: np.ndarray) -> Color:
    """Clasifica el color de los píxeles BGR (o grises) de una línea."""
    if pixeles.ndim == 1:
        return Color.NEGRO_GRIS
    hsv = cv2.cvtColor(pixeles.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV)[:, 0]
    if np.median(hsv[:, 1]) < SATURACION_MIN or np.median(hsv[:, 2]) < BRILLO_MIN:
        return Color.NEGRO_GRIS
    angulos = hsv[:, 0].astype(float) * np.pi / 90
    tono = np.degrees(np.arctan2(np.sin(angulos).mean(), np.cos(angulos).mean())) / 2 % 180
    if tono < 10 or tono >= 160:
        return Color.ROJO
    if 20 <= tono < 35:
        return Color.AMARILLO
    if 35 <= tono < 85:
        return Color.VERDE
    if 85 <= tono < 130:
        return Color.AZUL
    return Color.OTROS


def _huella(modo: ModoDeteccion, puntos: np.ndarray) -> str:
    """Identificador que depende solo del modo y de los puntos."""
    resumen = hashlib.blake2b(modo.value.encode() + puntos.astype(np.int32).tobytes(), digest_size=5)
    return resumen.hexdigest()


def identificadores_unicos(lineas: list[Linea]) -> list[Linea]:
    """Añade «-2», «-3»… a los repetidos, sin coincidir con los que ya existen."""
    usados = {linea.identificador for linea in lineas}
    vistos: dict[str, int] = {}
    unicas = []
    for linea in lineas:
        original = linea.identificador
        veces = vistos[original] = vistos.get(original, 0) + 1
        if veces > 1:
            while (nuevo := f"{original}-{veces}") in usados:
                veces += 1
            vistos[original] = veces
            usados.add(nuevo)
            linea = replace(linea, identificador=nuevo)
        unicas.append(linea)
    return unicas
