"""Reconocimiento de texto con Tesseract, opcional: `pytesseract` y el programa instalado.

Suele reconocer mejor que el de Windows el catalán, el euskera y el gallego. Sin él, el
resto del programa funciona igual.
"""

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.rotulos.agrupacion import Palabra
from imabraille.nucleo.rotulos.modelo import Rectangulo
from imabraille.nucleo.rotulos.ocr import ErrorOcr, LineaOcr

# Códigos de Tesseract de los idiomas de los contenidos.
CODIGOS = {"es": "spa", "ca": "cat", "eu": "eus", "gl": "glg"}
_SIN_TESSERACT = M_(
    "No se puede usar Tesseract: falta el paquete pytesseract o el programa Tesseract. "
    "El manual explica cómo instalarlos.")


def tesseract_disponible() -> bool:
    """True si están `pytesseract` y el programa Tesseract."""
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
    except Exception:  # noqa: BLE001 (sin el programa, pytesseract lanza errores variados)
        return False
    return True


class ReconocedorTesseract:
    """Cumple `ReconocedorTexto`; da la confianza de cada palabra."""

    def __init__(self, idioma: str = "es") -> None:
        self._codigo = CODIGOS.get(idioma.split("-")[0], "spa")

    def reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
        """Palabras de cada línea en el orden de Tesseract. Lanza `ErrorOcr`."""
        try:
            import pytesseract

            if self._codigo not in pytesseract.get_languages():
                raise ErrorOcr(M_(
                    "A Tesseract le falta el idioma «{codigo}». Instálelo con los demás datos "
                    "de idiomas de Tesseract.", codigo=self._codigo))
            datos = pytesseract.image_to_data(
                cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB), lang=self._codigo,
                output_type=pytesseract.Output.DICT)
        except ImportError as error:
            raise ErrorOcr(_SIN_TESSERACT) from error
        except (OSError, RuntimeError) as error:
            if isinstance(error, ErrorOcr):
                raise
            raise ErrorOcr(M_("Tesseract no ha podido reconocer el texto. {error}",
                              error=error)) from error
        return lineas_de_datos(datos)


def lineas_de_datos(datos: dict[str, list]) -> list[LineaOcr]:
    """Agrupa por líneas las palabras de `image_to_data`, sin las vacías."""
    lineas: dict[tuple[int, int, int], LineaOcr] = {}
    for i, texto in enumerate(datos["text"]):
        texto = str(texto).strip()
        if not texto or float(datos["conf"][i]) < 0:
            continue
        zona = Rectangulo(int(datos["left"][i]), int(datos["top"][i]),
                          max(1, int(datos["width"][i])), max(1, int(datos["height"][i])))
        clave = (datos["block_num"][i], datos["par_num"][i], datos["line_num"][i])
        lineas.setdefault(clave, []).append(Palabra(texto, zona, float(datos["conf"][i])))
    return list(lineas.values())
