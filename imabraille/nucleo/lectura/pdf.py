"""Lector de PDF con pypdfium2. Las páginas escaneadas se reconocen aparte (`escaneado.py`)."""

import ctypes
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import median

import cv2
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from imabraille.i18n import MN_, M_
from imabraille.nucleo.lectura.constructor import Constructor, texto_de_lista
from imabraille.nucleo.lectura.modelo import BloqueDocumento, Documento, ErrorDocumento
from imabraille.nucleo.lectura.parrafos_pdf import (
    LineaPdf,
    agrupar,
    niveles_de_titulo,
    posicion_de_imagen,
)

LADO_MIN_IMAGEN_PX = 100
# Una página con menos caracteres (sin contar espacios) se considera escaneada.
MIN_CARACTERES = 20
# Así marca PDFium el guion de fin de línea, y entonces no añade el salto de línea.
_GUION_FINAL = (0x02, 0xFFFE)
_GUIONES = "\u00ad\u2010"


def paginas_sin_texto(ruta: Path) -> list[int]:
    """Números (desde 1) de las páginas que se pueden reconocer con OCR."""
    with _abrir(ruta) as pdf:
        return [numero for numero, pagina in enumerate(pdf, 1)
                if _caracteres(pagina.get_textpage().get_text_range()) < MIN_CARACTERES]


def leer(
    ruta: Path, reconocidas: Mapping[int, Sequence[BloqueDocumento]] | None = None
) -> Documento:
    """Párrafos e imágenes página a página; avisa de las páginas sin texto.

    Las páginas de `reconocidas` (por número, desde 1) llevan esos bloques en lugar de lo
    que tengan en el archivo.
    """
    reconocidas = reconocidas or {}
    with _abrir(ruta) as pdf:
        paginas = [_leer_pagina(pagina) for pagina in pdf]
        titulo = pdf.get_metadata_value("Title")
    constructor = Constructor()
    niveles = iter(niveles_de_titulo([
        parte for numero, pagina in enumerate(paginas, 1) if numero not in reconocidas
        for parte in pagina if isinstance(parte, LineaPdf)]))
    for numero, pagina in enumerate(paginas, 1):
        if numero in reconocidas:
            constructor.anadir(reconocidas[numero])
            continue
        for parte in pagina:
            if isinstance(parte, bytes):
                constructor.imagen(parte)
                constructor.cerrar()
                continue
            nivel = next(niveles)
            elemento = texto_de_lista(parte.texto)
            constructor.texto(parte.texto if elemento is None else elemento)
            constructor.cerrar(nivel, 0 if elemento is None or nivel else 1)
    _avisar_sin_texto(paginas, reconocidas, constructor)
    return constructor.documento(titulo, ruta)


def _abrir(ruta: Path) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(ruta)
    except pdfium.PdfiumError as error:
        if "password" in str(error).lower():
            raise ErrorDocumento(M_(
                "«{nombre}» tiene contraseña. Guarde una copia sin ella y cárguela.",
                nombre=ruta.name)) from error
        raise


def _caracteres(texto: str) -> int:
    return len("".join(texto.split()))


def _avisar_sin_texto(
    paginas: list[list[LineaPdf | bytes]], reconocidas: Mapping[int, object],
    constructor: Constructor,
) -> None:
    vacias = [
        str(numero) for numero, pagina in enumerate(paginas, 1) if numero not in reconocidas
        and sum(_caracteres(p.texto) for p in pagina if isinstance(p, LineaPdf)) < MIN_CARACTERES
    ]
    if vacias:
        constructor.avisar(MN_(
            "La página {paginas} no tiene texto: puede que el documento esté escaneado. "
            "Pase antes un programa de reconocimiento de texto (OCR).",
            "Las páginas {paginas} no tienen texto: puede que el documento esté escaneado. "
            "Pase antes un programa de reconocimiento de texto (OCR).",
            len(vacias), paginas=", ".join(vacias)))


def _leer_pagina(pagina: pdfium.PdfPage) -> list[LineaPdf | bytes]:
    """Párrafos de la página con las imágenes (PNG) intercaladas según su posición."""
    parrafos = agrupar(_lineas(pagina.get_textpage()))
    imagenes = []
    for objeto in pagina.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        if min(objeto.get_px_size()) < LADO_MIN_IMAGEN_PX:
            continue
        x0, y0, x1, y1 = objeto.get_bounds()
        posicion = posicion_de_imagen(parrafos, x0, x1, (y0 + y1) / 2)
        imagenes.append((posicion, -y1, _a_png(objeto)))
    partes: list[LineaPdf | bytes] = list(parrafos)
    for posicion, _, datos in sorted(imagenes, key=lambda i: i[:2], reverse=True):
        partes.insert(posicion, datos)
    return partes


def _a_png(objeto: pdfium.PdfImage) -> bytes:
    """Imagen tal como se ve en la página, con su transparencia y a su tamaño en píxeles."""
    mapa = objeto.get_bitmap(render=True, scale_to_original=True)
    matriz = mapa.to_numpy()
    if mapa.format == pdfium_c.FPDFBitmap_BGRx:
        matriz = matriz[:, :, :3]
    return cv2.imencode(".png", matriz)[1].tobytes()


def _lineas(texto: pdfium.PdfTextPage) -> list[LineaPdf]:
    """Líneas en el orden del archivo, con su posición y su tamaño de letra."""
    lineas: list[LineaPdf] = []
    letras: list[int] = []
    cajas: list[tuple[float, float, float, float]] = []

    def cerrar() -> None:
        # PDFium da los caracteres poco comunes en dos mitades UTF-16.
        mitades = "".join(map(chr, letras)).encode("utf-16-le", "surrogatepass")
        contenido = mitades.decode("utf-16-le", "replace").strip()
        if contenido and contenido[-1] in _GUIONES:
            contenido = contenido[:-1] + "-"
        if contenido and cajas:
            x0, x1, y, tamanos = zip(*cajas)
            lineas.append(LineaPdf(contenido, min(x0), max(x1), median(y), median(tamanos)))
        letras.clear()
        cajas.clear()

    for indice in range(texto.count_chars()):
        codigo = pdfium_c.FPDFText_GetUnicode(texto, indice)
        if codigo in (0x0A, 0x0D):
            cerrar()
        elif codigo in _GUION_FINAL:
            letras.append(ord("-"))
            cerrar()
        elif codigo:
            letras.append(codigo)
            if not chr(codigo).isspace():
                cajas.append(_medir(texto, indice))
    cerrar()
    return lineas


def _medir(texto: pdfium.PdfTextPage, indice: int) -> tuple[float, float, float, float]:
    """Izquierda, derecha, base y tamaño de letra real de un carácter."""
    izquierda, _, derecha, _ = texto.get_charbox(indice, loose=True)
    matriz = pdfium_c.FS_MATRIX()
    pdfium_c.FPDFText_GetMatrix(texto, indice, ctypes.byref(matriz))
    # Muchos PDF dejan el tamaño en 1 y lo ponen en la matriz.
    escala = (matriz.c ** 2 + matriz.d ** 2) ** 0.5
    base = ctypes.c_double()
    pdfium_c.FPDFText_GetCharOrigin(texto, indice, ctypes.c_double(), base)
    return izquierda, derecha, base.value, pdfium_c.FPDFText_GetFontSize(texto, indice) * escala
