"""Copia en tinta: PDF con los puntos braille y su texto, para quien no lee braille.

Las medidas son milímetros desde la esquina superior izquierda de la hoja braille. El espejo
cambia el sitio de los puntos, la imagen y los textos, pero los textos se siguen leyendo.
"""

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from reportlab.lib.units import mm as PUNTOS_POR_MM
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from imabraille.i18n import N_, _
from imabraille.nucleo.ajustes_tinta import AjustesTinta, ModoTinta
from imabraille.nucleo.braille.imagen_texto import (
    COLUMNAS_CELDA,
    FILAS_CELDA,
    PASO_HORIZONTAL,
    PASO_VERTICAL,
)
from imabraille.nucleo.documento_braille import (
    LineaBraille,
    PaginaBraille,
    PaginaGrafica,
    PaginaTexto,
    comprobar_documento,
)
from imabraille.nucleo.imagen import Encaje, decodificar_imagen, encajar
from imabraille.nucleo.pagina import FORMATOS, Pagina
from imabraille.nucleo.serializacion import escribir_seguro

AVISO_SIN_CALIBRAR = N_(
    "Sin las medidas de la calibración, la superposición puede no coincidir con la hoja braille.")
_RADIO_MM = 0.75
_GRIS_PUNTOS = 0.3
_LETRA = "Helvetica"
_LETRA_MM = 7 / PUNTOS_POR_MM
# Desde el centro de la primera fila de puntos hasta la base del texto, en el hueco siguiente.
_BASE_LINEA_MM = 8.2
# Desde el centro de un rótulo: debajo de su clave o, si no la tiene, en el mismo sitio.
_BASE_CON_CLAVE_MM, _BASE_SIN_CLAVE_MM = 5.7, 0.9
_MARGEN_A4_MM = 10.0
_ATENUACION = 0.7  # parte de blanco que se mezcla con la imagen
_CALIDAD_JPEG = 85


@dataclass(frozen=True)
class OpcionesTinta:
    """Papel del documento braille y ajustes elegidos."""

    pagina: Pagina
    ajustes: AjustesTinta = AjustesTinta()


def exportar_tinta(
    paginas: Sequence[PaginaBraille], opciones: OpcionesTinta, ruta: Path
) -> tuple[str, ...]:
    """Guarda el PDF y devuelve los avisos. Lanza `DocumentoNoValido` u `OSError`."""
    escribir_seguro(ruta, generar_tinta(paginas, opciones))
    return avisos_tinta(paginas, opciones)


def avisos_tinta(paginas: Sequence[PaginaBraille], opciones: OpcionesTinta) -> tuple[str, ...]:
    """Lo que puede fallar en la copia."""
    avisos = []
    calibracion = opciones.ajustes.calibracion(opciones.pagina.modelo)
    if opciones.ajustes.modo is ModoTinta.REAL and calibracion is None:
        avisos.append(_(AVISO_SIN_CALIBRAR))
    sin_texto = sum(
        any(linea) and not texto
        for hoja in paginas if isinstance(hoja, PaginaTexto)
        for linea, texto in _lineas_con_texto(hoja))
    if sin_texto:
        avisos.append(
            _("Líneas braille sin su texto en tinta, porque no se conoce: {n}.").format(n=sin_texto))
    return tuple(avisos)


def generar_tinta(paginas: Sequence[PaginaBraille], opciones: OpcionesTinta) -> bytes:
    """Contenido del PDF, con una página por cada página braille."""
    comprobar_documento(paginas, opciones.pagina)
    salida = BytesIO()
    lienzo = Canvas(salida)
    lienzo.setTitle("Copia en tinta")
    if opciones.ajustes.modo is ModoTinta.REAL:
        lienzo.setViewerPreference("PrintScaling", "None")
    for hoja in paginas:
        dibujo = _Hoja(lienzo, opciones)
        if isinstance(hoja, PaginaGrafica):
            dibujo.grafica(hoja)
        else:
            dibujo.texto(hoja)
        lienzo.showPage()
    lienzo.save()
    return salida.getvalue()


def _lineas_con_texto(hoja: PaginaTexto) -> list[tuple[LineaBraille, str]]:
    textos = hoja.tinta or ("",) * len(hoja.lineas)
    return list(zip(hoja.lineas, textos, strict=True))


def texto_para_helvetica(texto: str) -> str:
    """En un renglón y sin la ele con punto de liblouis ni letras descompuestas, que no tiene."""
    texto = unicodedata.normalize("NFC", texto).replace("ŀ", "l·").replace("Ŀ", "L·")
    return " ".join(texto.split())


class _Hoja:
    """Dibuja una página. (`_x0`, `_y0`) es el centro del primer punto de la hoja braille."""

    def __init__(self, lienzo: Canvas, opciones: OpcionesTinta) -> None:
        pagina, ajustes = opciones.pagina, opciones.ajustes
        self._lienzo, self._pagina, self._ajustes = lienzo, pagina, ajustes
        self._x0, self._y0 = pagina.margen_izquierdo_mm, pagina.margen_superior_mm
        ancho, alto, escala = pagina.ancho_mm, pagina.alto_mm, 1.0
        if ajustes.modo is ModoTinta.REAL:
            calibracion = ajustes.calibracion(pagina.modelo)
            if calibracion is not None:
                self._x0, self._y0 = calibracion.izquierda_mm, calibracion.arriba_mm
        else:
            ancho, alto = FORMATOS["A4"]
            if pagina.ancho_mm > pagina.alto_mm:
                ancho, alto = alto, ancho
            escala = min(
                1.0, (ancho - 2 * _MARGEN_A4_MM) / pagina.ancho_mm,
                (alto - 2 * _MARGEN_A4_MM) / pagina.alto_mm)
        lienzo.setPageSize((ancho * PUNTOS_POR_MM, alto * PUNTOS_POR_MM))
        # Desde aquí se dibuja en mm de la hoja braille, centrada en la página.
        lienzo.scale(PUNTOS_POR_MM, PUNTOS_POR_MM)
        lienzo.translate(
            (ancho - pagina.ancho_mm * escala) / 2, (alto - pagina.alto_mm * escala) / 2)
        lienzo.scale(escala, escala)

    def texto(self, hoja: PaginaTexto) -> None:
        """Celdas de cada línea y, debajo, su texto en tinta."""
        for fila, (linea, texto) in enumerate(_lineas_con_texto(hoja)):
            y = self._y0 + fila * PASO_VERTICAL / 100
            for celda, mascara in enumerate(linea):
                for punto in range(6):
                    if mascara >> punto & 1:
                        columna, en_columna = divmod(punto, len(FILAS_CELDA))
                        self._punto(
                            self._x0 + (celda * PASO_HORIZONTAL + COLUMNAS_CELDA[columna]) / 100,
                            y + FILAS_CELDA[en_columna] / 100)
            if texto:
                inicio = next((n for n, mascara in enumerate(linea) if mascara), 0)
                self._escribir(
                    texto, self._x0 + inicio * PASO_HORIZONTAL / 100, y + _BASE_LINEA_MM)

    def grafica(self, hoja: PaginaGrafica) -> None:
        """Imagen atenuada, si se pide, puntos y rótulos en su sitio."""
        imagen = decodificar_imagen(hoja.imagen, "imagen original") if hoja.imagen else None
        encaje = None if imagen is None else hoja.encaje or encajar(
            imagen.shape[1], imagen.shape[0], self._pagina)
        if imagen is not None and self._ajustes.imagen:
            self._imagen(imagen, encaje)
        for fila, columna in np.argwhere(hoja.malla.matriz).tolist():
            x, y = hoja.malla.punto_a_mm(fila, columna)
            self._punto(self._x0 + x, self._y0 + y)
        if imagen is None:
            return
        for rotulo in hoja.rotulos:
            x, y = encaje.a_mm(*rotulo.rectangulo.centro)
            base = _BASE_CON_CLAVE_MM if rotulo.clave else _BASE_SIN_CLAVE_MM
            texto = f"{rotulo.clave}: {rotulo.texto}" if rotulo.clave else rotulo.texto
            self._escribir(texto, self._x0 + x, self._y0 + y + base, centrado=True)

    def _x(self, x: float) -> float:
        return self._pagina.ancho_mm - x if self._ajustes.espejo else x

    def _punto(self, x: float, y: float) -> None:
        self._lienzo.setFillGray(_GRIS_PUNTOS)
        self._lienzo.circle(self._x(x), self._pagina.alto_mm - y, _RADIO_MM, stroke=0, fill=1)

    def _escribir(self, texto: str, x: float, base: float, centrado: bool = False) -> None:
        """Escribe sin salir de la hoja. En espejo, el texto acaba donde empieza el braille."""
        texto = texto_para_helvetica(texto)
        lienzo, ancho = self._lienzo, self._lienzo.stringWidth(texto, _LETRA, _LETRA_MM)
        izquierda = self._x(x)
        if centrado:
            izquierda -= ancho / 2
        elif self._ajustes.espejo:
            izquierda -= ancho
        izquierda = max(min(izquierda, self._pagina.ancho_mm - ancho), 0)
        lienzo.setFillGray(0)
        lienzo.setFont(_LETRA, _LETRA_MM)
        lienzo.drawString(izquierda, max(self._pagina.alto_mm - base, _LETRA_MM / 4), texto)

    def _imagen(self, imagen: np.ndarray, encaje: Encaje) -> None:
        if self._ajustes.espejo:
            imagen = imagen[:, ::-1]
        clara = np.rint(imagen * (1 - _ATENUACION) + 255 * _ATENUACION).astype(np.uint8)
        datos = cv2.imencode(".jpg", clara, [cv2.IMWRITE_JPEG_QUALITY, _CALIDAD_JPEG])[1]
        alto, ancho = (lado * encaje.mm_por_px for lado in imagen.shape[:2])
        x, y = encaje.a_mm(0, 0)
        izquierda = self._x(self._x0 + x) - (ancho if self._ajustes.espejo else 0)
        self._lienzo.drawImage(
            ImageReader(BytesIO(datos.tobytes())), izquierda,
            self._pagina.alto_mm - (self._y0 + y) - alto, ancho, alto)
