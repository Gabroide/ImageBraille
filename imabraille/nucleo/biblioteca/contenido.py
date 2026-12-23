"""El trabajo que guarda una entrada, su lectura y su miniatura."""

from collections.abc import Sequence

import cv2
import numpy as np

from imabraille.nucleo.braille.imagen_texto import (
    COLUMNAS_CELDA, FILAS_CELDA, PASO_HORIZONTAL, PASO_VERTICAL,
)
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.formato import escribir_ficha, leer_ficha
from imabraille.nucleo.fichas.material import MaterialCargado
from imabraille.nucleo.fichas.modelo import Ficha, Version
from imabraille.nucleo.imagen import codificar_png
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import (
    EstadoDibujo, Proyecto, ProyectoDocumento, escribir_proyecto, leer_proyecto,
)

from .entrada import TipoEntrada

Contenido = Proyecto | ProyectoDocumento | EstadoDibujo | Ficha

_PX_POR_MM = 2
_RADIO_MM = 0.75
_GRIS = 77  # como los puntos de la copia en tinta
_FRACCION = 4  # bits de fracción de píxel en las coordenadas de OpenCV


def tipo_de(contenido: Contenido) -> TipoEntrada:
    """Si es una ficha u otro proyecto."""
    return TipoEntrada.FICHA if isinstance(contenido, Ficha) else TipoEntrada.PROYECTO


def escribir(contenido: Contenido) -> bytes:
    """Archivo del trabajo. De una ficha, la plantilla, que no sabe nada del alumnado.

    Lanza `ErrorFicha`.
    """
    if isinstance(contenido, Ficha):
        return escribir_ficha(contenido)
    return escribir_proyecto(contenido)


def leer(tipo: TipoEntrada, datos: bytes, nombre: str) -> Contenido:
    """Lanza `FichaNoValida` o `ProyectoNoValido`; `nombre` es para sus mensajes."""
    if tipo is TipoEntrada.FICHA:
        return leer_ficha(datos, nombre)
    return leer_proyecto(datos, nombre)


def paginas_de(contenido: Contenido, tabla: Tabla) -> tuple[PaginaBraille, ...]:
    """Páginas del trabajo en su papel; las de una ficha, para nadie y con su propia tabla.

    Lanza `ValueError` o `ErrorTraduccion` si no se puede componer.
    """
    if isinstance(contenido, Ficha):
        return tuple(componer(contenido))
    estado = contenido if isinstance(contenido, EstadoDibujo) else contenido.estado
    return MaterialCargado("", contenido, Version.SOLUCIONARIO).componer(
        estado.pagina, tabla, "").paginas


def papel_de(contenido: Contenido) -> Pagina:
    """El papel de cada una de sus hojas."""
    if isinstance(contenido, Ficha | EstadoDibujo):
        return contenido.pagina
    return contenido.estado.pagina


def dibujar_miniatura(paginas: Sequence[PaginaBraille], papel: Pagina) -> bytes:
    """PNG con los puntos del primer gráfico o, si no hay ninguno, de la primera página."""
    hoja = next((h for h in paginas if isinstance(h, PaginaGrafica)), paginas[0])
    if isinstance(hoja, PaginaGrafica):
        puntos = [hoja.malla.punto_a_mm(f, c) for f, c in np.argwhere(hoja.malla.matriz).tolist()]
    else:
        puntos = [
            ((celda * PASO_HORIZONTAL + COLUMNAS_CELDA[punto // 3]) / 100,
             (fila * PASO_VERTICAL + FILAS_CELDA[punto % 3]) / 100)
            for fila, linea in enumerate(hoja.lineas) for celda, mascara in enumerate(linea)
            for punto in range(6) if mascara >> punto & 1]
    escala = _PX_POR_MM * 2**_FRACCION
    lienzo = np.full(
        (round(papel.alto_mm * _PX_POR_MM), round(papel.ancho_mm * _PX_POR_MM)), 255, np.uint8)
    for x, y in puntos:
        centro = (round((papel.margen_izquierdo_mm + x) * escala),
                  round((papel.margen_superior_mm + y) * escala))
        cv2.circle(
            lienzo, centro, round(_RADIO_MM * escala), _GRIS, cv2.FILLED, cv2.LINE_AA, _FRACCION)
    return codificar_png(lienzo)
