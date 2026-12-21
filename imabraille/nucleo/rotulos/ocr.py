"""Reconocimiento de texto con el OCR integrado de Windows (paquetes de pywinrt).

Los paquetes se cargan al usarlos: sin ellos el resto del programa funciona igual.
"""

import asyncio
import math
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Protocol

import cv2
import numpy as np

from imabraille.i18n import M_, Mensaje, unir
from imabraille.nucleo.rotulos.agrupacion import Palabra
from imabraille.nucleo.rotulos.modelo import Rectangulo

if TYPE_CHECKING:
    from winrt.windows.media.ocr import OcrEngine, OcrResult

IDIOMA_PREDETERMINADO = "es"
# Si la altura mediana de las palabras no llega a esto, se amplía la imagen al doble.
ALTURA_MIN_PX = 20
LIMITE_S = 60
NO_INSTALADO = M_("(no instalado en Windows)")
LineaOcr = list[Palabra]
_SIN_OCR = M_(
    "No se puede usar el reconocimiento de texto de Windows: faltan los paquetes de pywinrt o "
    "esta versión de Windows no lo incluye.")


class ErrorOcr(RuntimeError):
    """No se puede reconocer el texto; el mensaje es para el usuario."""


class ReconocedorTexto(Protocol):
    """Busca texto en una imagen BGR de 8 bits."""

    def reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
        """Palabras de cada línea, con su zona en píxeles. Lanza `ErrorOcr`."""


def idiomas_instalados() -> dict[str, str]:
    """Código y nombre de cada idioma del OCR de Windows. Lanza `ErrorOcr` si no se carga."""
    try:
        from winrt.windows.media.ocr import OcrEngine

        return {i.language_tag: i.display_name for i in OcrEngine.available_recognizer_languages}
    except (ImportError, OSError) as error:
        raise ErrorOcr(_SIN_OCR) from error


def idiomas_ofrecidos(instalados: dict[str, str], guardado: str) -> list[tuple[str, str]]:
    """Código y nombre de los idiomas de la lista; con aviso los que faltan en Windows.

    Siempre están el castellano y el guardado, aunque no estén instalados.
    """
    opciones = list(instalados.items())
    for idioma in dict.fromkeys((IDIOMA_PREDETERMINADO, guardado)):
        if posicion_idioma(opciones, idioma) is None:
            nombre = M_("español") if idioma == IDIOMA_PREDETERMINADO else idioma
            opciones.append((idioma, unir((nombre, NO_INSTALADO))))
    return opciones


def posicion_idioma(opciones: list[tuple[str, str]], idioma: str) -> int | None:
    """Posición del idioma o de una de sus variantes: «es» vale por «es-ES»."""
    codigos = [codigo for codigo, _ in opciones]
    iguales = [c for c in codigos if c == idioma] or [
        c for c in codigos if c.startswith(f"{idioma}-")]
    return codigos.index(iguales[0]) if iguales else None


def idioma_ocr(idioma: str, instalados: dict[str, str]) -> tuple[str, Mensaje | None]:
    """Idioma del OCR para textos en `idioma` («es», «ca», «eu» o «gl») y aviso si falta.

    Si Windows no lo tiene, se usa el castellano y el aviso lo dice.
    """
    opciones = list(instalados.items())
    for codigo in dict.fromkeys((idioma, IDIOMA_PREDETERMINADO)):
        posicion = posicion_idioma(opciones, codigo)
        if posicion is not None:
            break
    elegido = IDIOMA_PREDETERMINADO if posicion is None else opciones[posicion][0]
    if codigo == idioma and posicion is not None:
        return elegido, None
    return elegido, M_(
        "El reconocimiento de texto de Windows no tiene el idioma «{idioma}»: se usa el "
        "castellano y pueden fallar los caracteres propios (ç, à, ò, ï, l·l, tx, tz…).",
        idioma=idioma)


def ayuda_idioma(idioma: str) -> str:
    """Cómo instalar en Windows un idioma del OCR."""
    codigo = {"es": "es-ES", "ca": "ca-ES"}.get(idioma, idioma)
    return M_(
        "Falta en Windows el reconocimiento de texto para el idioma «{codigo}». Instálelo en "
        "Configuración, Hora e idioma, Idioma y región, o en PowerShell como administrador con: "
        "{orden}", codigo=codigo,
        orden=f'Add-WindowsCapability -Online -Name "Language.OCR~~~{codigo}~0.0.1.0"')


class ReconocedorWindows:
    """Cumple `ReconocedorTexto`. Se puede llamar desde cualquier hilo."""

    def __init__(self, idioma: str = IDIOMA_PREDETERMINADO) -> None:
        self._idioma = idioma

    def reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
        """Espera a que termine: hay que llamarlo fuera del hilo de la interfaz."""
        with ThreadPoolExecutor(1, "ocr") as hilo:
            try:
                return hilo.submit(asyncio.run, self._reconocer(imagen)).result()
            except ImportError as error:
                raise ErrorOcr(_SIN_OCR) from error
            except TimeoutError as error:
                raise ErrorOcr(M_("El reconocimiento de texto tarda demasiado.")) from error
            except OSError as error:
                raise ErrorOcr(M_(
                    "Windows no ha podido reconocer el texto. {error}", error=error)) from error

    async def _reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine

        motor = OcrEngine.try_create_from_language(Language(self._idioma))
        if motor is None:
            raise ErrorOcr(ayuda_idioma(self._idioma))
        escala = min(1.0, OcrEngine.max_image_dimension / max(imagen.shape[:2]))
        lineas = await self._pasada(motor, imagen, escala)
        alturas = [p.rectangulo.alto for linea in lineas for p in linea]
        cabe = 2 * max(imagen.shape[:2]) <= OcrEngine.max_image_dimension
        if cabe and (not alturas or np.median(alturas) < ALTURA_MIN_PX):
            lineas = await self._pasada(motor, imagen, 2.0) or lineas
        return lineas

    @staticmethod
    async def _pasada(motor: "OcrEngine", imagen: np.ndarray, escala: float) -> list[LineaOcr]:
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.storage.streams import DataWriter

        if escala != 1:
            imagen = cv2.resize(imagen, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
        alto, ancho = imagen.shape[:2]
        escritor = DataWriter()
        escritor.write_bytes(cv2.cvtColor(imagen, cv2.COLOR_BGR2RGBA).tobytes())
        mapa = SoftwareBitmap.create_copy_from_buffer(
            escritor.detach_buffer(), BitmapPixelFormat.RGBA8, ancho, alto)
        resultado = await asyncio.wait_for(motor.recognize_async(mapa), LIMITE_S)
        return _leer(resultado, ancho, alto, escala)


def _leer(resultado: "OcrResult", ancho: int, alto: int, escala: float) -> list[LineaOcr]:
    angulo = math.radians(resultado.text_angle or 0.0)
    lineas = []
    for linea in resultado.lines:
        palabras = []
        for palabra in linea.words:
            caja = palabra.bounding_rect
            zona = girar((caja.x, caja.y, caja.width, caja.height), angulo, ancho, alto, escala)
            palabras.append(Palabra(palabra.text, zona))
        lineas.append(palabras)
    return lineas


def girar(
    caja: tuple[float, float, float, float], angulo: float, ancho: int, alto: int, escala: float
) -> Rectangulo:
    """Zona en la imagen original de una caja (x, y, ancho, alto) del OCR.

    Windows da las cajas con el texto ya enderezado: hay que girarlas `angulo` radianes, en el
    sentido de las agujas del reloj, alrededor del centro de la imagen.
    """
    x, y, w, h = caja
    esquinas = np.array([(x, y), (x + w, y), (x, y + h), (x + w, y + h)])
    centro = np.array([ancho / 2, alto / 2])
    seno, coseno = math.sin(angulo), math.cos(angulo)
    puntos = ((esquinas - centro) @ np.array([[coseno, seno], [-seno, coseno]]) + centro) / escala
    x0, y0 = np.floor(puntos.min(axis=0) + 1e-6).astype(int).tolist()
    x1, y1 = np.ceil(puntos.max(axis=0) - 1e-6).astype(int).tolist()
    return Rectangulo(x0, y0, max(1, x1 - x0), max(1, y1 - y0))
