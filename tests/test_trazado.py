"""Detección de líneas con imágenes sintéticas generadas con numpy."""

import time

import cv2
import numpy as np
import pytest

from imabraille.nucleo.linea import Color, Orientacion, detectar_lineas
from imabraille.nucleo.preproceso import preprocesar
from imabraille.nucleo.trazado import ModoDeteccion


def lienzo(alto: int = 200, ancho: int = 200) -> np.ndarray:
    return np.full((alto, ancho, 3), 255, np.uint8)


def detectar(imagen: np.ndarray, modo: ModoDeteccion = ModoDeteccion.TRAZOS):
    return detectar_lineas(imagen, preprocesar(imagen), modo)


def test_segmento():
    imagen = lienzo()
    cv2.line(imagen, (20, 100), (180, 100), (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 1
    linea = lineas[0]
    assert not linea.cerrada
    assert linea.longitud_px == pytest.approx(160, abs=8)
    assert linea.orientacion is Orientacion.HORIZONTAL
    assert linea.color is Color.NEGRO_GRIS
    assert linea.contraste > 90
    assert linea.exterior


def test_cruz_da_dos_lineas():
    imagen = lienzo()
    cv2.line(imagen, (20, 100), (180, 100), (0, 0, 0), 3)
    cv2.line(imagen, (100, 20), (100, 180), (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 2
    assert {l.orientacion for l in lineas} == {Orientacion.HORIZONTAL, Orientacion.VERTICAL}
    assert all(l.longitud_px > 150 for l in lineas)


def test_cruz_diagonal_da_dos_lineas():
    imagen = lienzo()
    cv2.line(imagen, (20, 20), (180, 180), (0, 0, 0), 3)
    cv2.line(imagen, (20, 180), (180, 20), (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 2
    assert all(l.orientacion is Orientacion.DIAGONAL for l in lineas)


def test_rectangulo_cerrado():
    imagen = lienzo()
    cv2.rectangle(imagen, (40, 50), (160, 150), (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 1
    assert lineas[0].cerrada
    assert lineas[0].longitud_px == pytest.approx(440, rel=0.05)


def test_circulo_es_una_curva():
    imagen = lienzo()
    cv2.circle(imagen, (100, 100), 60, (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 1
    assert lineas[0].cerrada
    assert lineas[0].orientacion is Orientacion.CURVA
    assert lineas[0].longitud_px == pytest.approx(2 * np.pi * 60, rel=0.1)


def test_arco_abierto_es_curva():
    imagen = lienzo()
    cv2.ellipse(imagen, (100, 100), (60, 60), 0, 0, 180, (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 1
    assert not lineas[0].cerrada
    assert lineas[0].orientacion is Orientacion.CURVA


def test_trazo_grueso_da_una_linea():
    imagen = lienzo()
    imagen[93:108, 30:170] = 0
    lineas = detectar(imagen)
    assert len(lineas) == 1
    assert lineas[0].grosor_px == pytest.approx(15, abs=2)
    assert lineas[0].orientacion is Orientacion.HORIZONTAL


def test_figuras_anidadas_en_trazos():
    imagen = lienzo()
    cv2.rectangle(imagen, (20, 20), (180, 180), (0, 0, 0), 3)
    cv2.rectangle(imagen, (70, 70), (130, 130), (0, 0, 0), 3)
    lineas = detectar(imagen)
    assert len(lineas) == 2
    grande = max(lineas, key=lambda l: l.longitud_px)
    pequena = min(lineas, key=lambda l: l.longitud_px)
    assert grande.exterior and not pequena.exterior


def test_figuras_anidadas_en_bordes():
    imagen = lienzo(300, 300)  # Fondo blanco mayoritario: sin inversión automática.
    cv2.rectangle(imagen, (20, 20), (180, 180), (0, 0, 0), -1)
    cv2.rectangle(imagen, (70, 70), (130, 130), (255, 255, 255), -1)
    lineas = detectar(imagen, ModoDeteccion.BORDES)
    assert len(lineas) == 2
    assert all(l.cerrada for l in lineas)
    grande = max(lineas, key=lambda l: l.longitud_px)
    pequena = min(lineas, key=lambda l: l.longitud_px)
    assert grande.exterior and not pequena.exterior


def test_bordes_con_canny():
    imagen = lienzo()
    cv2.rectangle(imagen, (40, 40), (160, 160), (0, 0, 0), -1)
    lineas = detectar(imagen, ModoDeteccion.BORDES_CANNY)
    assert len(lineas) >= 1
    assert max(l.longitud_px for l in lineas) == pytest.approx(480, rel=0.1)


def test_colores():
    imagen = lienzo()
    cv2.line(imagen, (20, 60), (180, 60), (0, 0, 255), 5)
    cv2.line(imagen, (20, 140), (180, 140), (255, 0, 0), 5)
    lineas = detectar(imagen)
    assert len(lineas) == 2
    arriba, abajo = sorted(lineas, key=lambda l: l.puntos[0][1])
    assert arriba.color is Color.ROJO
    assert abajo.color is Color.AZUL


def test_identificador_estable():
    imagen = lienzo()
    cv2.line(imagen, (20, 100), (180, 100), (0, 0, 0), 3)
    cv2.circle(imagen, (100, 100), 60, (0, 0, 0), 3)
    primera = [l.identificador for l in detectar(imagen)]
    segunda = [l.identificador for l in detectar(imagen)]
    assert primera == segunda
    assert len(set(primera)) == len(primera)


def test_imagen_vacia():
    assert detectar(lienzo()) == []


def test_imagen_grande_en_menos_de_tres_segundos():
    imagen = np.full((2000, 2000, 3), 255, np.uint8)
    for i in range(30):
        cv2.line(imagen, (0, i * 60 + 20), (1999, (i * 97) % 2000), (0, 0, 0), 3)
        cv2.circle(imagen, (1000, 1000), i * 30 + 15, (0, 0, 0), 2)
    inicio = time.perf_counter()
    lineas = detectar(imagen)
    assert time.perf_counter() - inicio < 3
    assert len(lineas) > 30
