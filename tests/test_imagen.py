"""Carga de imágenes y encaje en la página, con imágenes sintéticas."""

import struct
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.nucleo.imagen import LADO_MAX_PX, ImagenNoValida, cargar, encajar
from imabraille.nucleo.pagina import Pagina


def _guardar(ruta: Path, imagen: np.ndarray, extension: str = ".png") -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    correcto, datos = cv2.imencode(extension, imagen)
    assert correcto
    datos.tofile(str(ruta))
    return ruta


def _jpeg_con_orientacion(imagen: np.ndarray, orientacion: int) -> bytes:
    """JPEG con un segmento EXIF mínimo que solo lleva la etiqueta de orientación."""
    _, datos = cv2.imencode(".jpg", imagen)
    tiff = b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", 1)
    tiff += struct.pack("<HHIHH", 0x0112, 3, 1, orientacion, 0) + struct.pack("<I", 0)
    exif = b"Exif\x00\x00" + tiff
    app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
    crudo = datos.tobytes()
    return crudo[:2] + app1 + crudo[2:]


def test_ruta_con_tildes_y_espacios(tmp_path: Path) -> None:
    imagen = np.full((30, 50, 3), 255, np.uint8)
    imagen[10:20, 5:45] = 0
    ruta = _guardar(tmp_path / "carpeta ñandú" / "dibujo ácido.png", imagen)
    cargada = cargar(ruta)
    assert cargada.shape == (30, 50, 3)
    assert cargada.dtype == np.uint8
    np.testing.assert_array_equal(cargada, imagen)


def test_png_transparente_queda_con_fondo_blanco(tmp_path: Path) -> None:
    bgra = np.zeros((20, 20, 4), np.uint8)  # negro totalmente transparente
    bgra[5:15, 5:15] = (0, 0, 0, 255)  # cuadrado negro opaco
    bgra[0, 0] = (0, 0, 0, 128)  # medio transparente
    cargada = cargar(_guardar(tmp_path / "transparente.png", bgra))
    assert cargada.shape == (20, 20, 3)
    assert (cargada[1, 1] == 255).all()
    assert (cargada[10, 10] == 0).all()
    assert 120 <= int(cargada[0, 0, 0]) <= 135


def test_orientacion_exif_se_aplica(tmp_path: Path) -> None:
    imagen = np.full((20, 40, 3), 255, np.uint8)
    imagen[:, :10] = 0  # franja negra a la izquierda
    ruta = tmp_path / "girada.jpg"
    ruta.write_bytes(_jpeg_con_orientacion(imagen, 6))  # 6: girar 90° a la derecha
    cargada = cargar(ruta)
    assert cargada.shape[:2] == (40, 20)
    assert cargada[:10].mean() < 60  # la franja pasa a estar arriba
    assert cargada[-10:].mean() > 200


def test_lado_mayor_limitado_conserva_proporcion(tmp_path: Path) -> None:
    imagen = np.full((1000, 3000), 200, np.uint8)
    cargada = cargar(_guardar(tmp_path / "grande.png", imagen))
    alto, ancho = cargada.shape[:2]
    assert ancho == LADO_MAX_PX
    assert alto == round(1000 * LADO_MAX_PX / 3000)
    assert cargada.ndim == 3


def test_archivo_inexistente_o_no_imagen(tmp_path: Path) -> None:
    with pytest.raises(ImagenNoValida):
        cargar(tmp_path / "no existe.png")
    texto = tmp_path / "texto.png"
    texto.write_text("esto no es una imagen", encoding="utf-8")
    with pytest.raises(ImagenNoValida):
        cargar(texto)


@pytest.mark.parametrize("ancho_px, alto_px", [(400, 100), (100, 400), (300, 300)])
def test_encaje_conserva_proporcion_y_centra(ancho_px: int, alto_px: int) -> None:
    pagina = Pagina.desde_formato("A4")
    ancho_mm = (pagina.columnas - 1) * pagina.distancia_mm
    alto_mm = (pagina.filas - 1) * pagina.distancia_mm
    encaje = encajar(ancho_px, alto_px, pagina)
    x0, y0 = encaje.a_mm(0, 0)
    x1, y1 = encaje.a_mm(ancho_px, alto_px)
    assert (x1 - x0) / (y1 - y0) == pytest.approx(ancho_px / alto_px)
    assert x0 >= -1e-9 and y0 >= -1e-9
    assert x1 <= ancho_mm + 1e-9 and y1 <= alto_mm + 1e-9
    assert x0 == pytest.approx(ancho_mm - x1)  # centrada en horizontal
    assert y0 == pytest.approx(alto_mm - y1)  # centrada en vertical
    assert x0 == pytest.approx(0) or y0 == pytest.approx(0)  # toca un borde


def test_encaje_rechaza_tamano_vacio() -> None:
    with pytest.raises(ValueError):
        encajar(0, 10, Pagina.desde_formato("A4"))
