"""PDF escaneados: reconstrucción con un reconocedor falso, revisión y lector de PDF."""

import sys
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.cancelacion import Cancelado, seguir
from imabraille.nucleo.lectura.escaneado import (
    PaginaLeida,
    leer_pagina,
    reconocer,
    reconocer_imagen,
    reconstruir,
)
from imabraille.nucleo.lectura.modelo import Elemento_lista, Imagen, Parrafo, Titulo
from imabraille.nucleo.lectura.pdf import leer, paginas_sin_texto
from imabraille.nucleo.lectura.revision import componer, leer_texto, mover
from imabraille.nucleo.rotulos.agrupacion import Palabra
from imabraille.nucleo.rotulos.modelo import Rectangulo
from imabraille.nucleo.rotulos.ocr import ErrorOcr, LineaOcr, ReconocedorWindows, idiomas_instalados
from imabraille.nucleo.rotulos.tesseract import lineas_de_datos

ANCHO = 2480
LETRA = 15


def linea(texto: str, x: int, y: int, alto: int = 30, dudosas: tuple[str, ...] = ()) -> LineaOcr:
    """Palabras seguidas desde (x, y), separadas por una letra."""
    palabras = []
    for palabra in texto.split():
        confianza = 20.0 if palabra in dudosas else 95.0
        palabras.append(Palabra(palabra, Rectangulo(x, y, LETRA * len(palabra), alto), confianza))
        x += LETRA * (len(palabra) + 1)
    return palabras


def pagina(*lineas: LineaOcr, numero: int = 1) -> PaginaLeida:
    return PaginaLeida(numero, ANCHO, tuple(lineas), ())


def bloques(*paginas: PaginaLeida) -> list:
    return [b for p in reconstruir(paginas) for b in p.bloques]


class Falso:
    """Reconocedor que devuelve siempre las mismas líneas."""

    def __init__(self, lineas: list[LineaOcr]) -> None:
        self.lineas = lineas
        self.llamadas = 0

    def reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
        self.llamadas += 1
        return [list(linea) for linea in self.lineas]


def test_parrafos_por_salto_y_por_sangria() -> None:
    resultado = bloques(pagina(
        linea("Primera línea del primer", 200, 300), linea("párrafo termina aquí.", 200, 340),
        linea("Segundo párrafo tras", 200, 440), linea("un salto grande.", 200, 480),
        linea("Tercero con sangría.", 290, 520)))
    assert resultado == [
        Parrafo("Primera línea del primer párrafo termina aquí."),
        Parrafo("Segundo párrafo tras un salto grande."), Parrafo("Tercero con sangría.")]


def test_titulos_por_altura_con_niveles() -> None:
    resultado = bloques(pagina(
        linea("Capítulo uno", 200, 100, alto=60), linea("Sección", 200, 200, alto=45),
        linea("Texto normal de la", 200, 300), linea("sección primera.", 200, 340),
        linea("Más texto normal.", 200, 380)))
    assert resultado[:2] == [Titulo(1, "Capítulo uno"), Titulo(2, "Sección")]
    assert resultado[2] == Parrafo("Texto normal de la sección primera. Más texto normal.")


def test_listas_con_vineta_numero_y_letra() -> None:
    resultado = bloques(pagina(
        linea("Compra:", 200, 100), linea("• pan", 230, 140), linea("1. leche y", 230, 180),
        linea("galletas", 280, 220), linea("b) fruta", 230, 260), linea("-5 grados.", 200, 360)))
    assert resultado == [
        Parrafo("Compra:"), Elemento_lista(1, "pan"), Elemento_lista(1, "1. leche y galletas"),
        Elemento_lista(1, "b) fruta"), Parrafo("-5 grados.")]


def test_dos_columnas_se_leen_por_orden() -> None:
    izquierda = ["La columna izquierda", "empieza aquí y", "sigue hasta abajo."]
    derecha = ["La derecha va", "después de la otra", "columna entera."]
    lineas = [linea("Título que cruza las dos columnas", 300, 100, alto=50)]
    for i, (a, b) in enumerate(zip(izquierda, derecha, strict=True)):
        lineas += [linea(a, 150, 300 + 40 * i), linea(b, 1350, 300 + 40 * i)]
    resultado = bloques(pagina(*lineas))
    assert resultado == [
        Titulo(1, "Título que cruza las dos columnas"),
        Parrafo("La columna izquierda empieza aquí y sigue hasta abajo."),
        Parrafo("La derecha va después de la otra columna entera.")]


def test_union_de_guiones_segun_frecuencia() -> None:
    resultado = bloques(pagina(
        linea("Una pala-", 200, 100), linea("bra partida y la", 200, 140),
        linea("ruta Madrid-", 200, 180), linea("Barcelona; otra", 200, 220),
        linea("vez covid-", 200, 260), linea("vacuna y covid", 200, 300),
        linea("con vacuna.", 200, 340)))
    texto = resultado[0].texto
    assert "palabra partida" in texto
    assert "Madrid-Barcelona;" in texto
    assert "covid-vacuna" in texto  # «covid» y «vacuna» salen sueltas en el documento


def test_guion_entre_paginas_no_se_une() -> None:
    resultado = bloques(
        pagina(linea("Termina con pala-", 200, 100)),
        pagina(linea("bra en otra página.", 200, 100), numero=2))
    assert resultado == [Parrafo("Termina con pala-"), Parrafo("bra en otra página.")]


def test_figura_detectada_y_colocada() -> None:
    imagen = np.full((3508, ANCHO, 3), 255, np.uint8)
    imagen[1000:1800, 600:1800] = 40
    lineas = [linea("Texto de arriba.", 200, 300), linea("Rótulo", 700, 1100),
              linea("Texto de abajo.", 200, 2300)]
    leida = leer_pagina(1, imagen, Falso(lineas))
    assert [z for z, _ in leida.figuras] == [Rectangulo(600, 1000, 1200, 800)]
    resultado = reconstruir([leida])[0]
    assert resultado.bloques[0] == Parrafo("Texto de arriba.")
    assert isinstance(resultado.bloques[1], Imagen)
    assert resultado.bloques[2] == Parrafo("Texto de abajo.")  # sin «Rótulo», que es de la figura


def test_el_texto_no_es_figura_y_el_borde_tampoco() -> None:
    imagen = np.full((3508, ANCHO, 3), 255, np.uint8)
    imagen[:, :80] = 0  # sombra del escáner
    lineas = []
    for i in range(30):
        y = 400 + 45 * i
        imagen[y:y + 30, 200:2200:20] = 0
        lineas.append([Palabra("x" * 10, Rectangulo(200, y, 2000, 30))])
    assert leer_pagina(1, imagen, Falso(lineas)).figuras == ()


def test_franjas_sin_lineas_repetidas() -> None:
    class PorFranja:
        def reconocer(self, imagen: np.ndarray) -> list[LineaOcr]:
            # Una línea cada 100 px de la franja, como si la imagen tuviera texto regular.
            return [linea(f"y{y}", 10, y) for y in range(50, imagen.shape[0] - 30, 100)]

    lineas = reconocer_imagen(np.zeros((9000, 100, 3), np.uint8), PorFranja())
    arriba = sorted(palabras[0].rectangulo.y for palabras in lineas)
    assert len(arriba) == len(set(arriba))
    assert all(b - a <= 100 for a, b in zip(arriba, arriba[1:]))
    assert arriba[0] == 50 and arriba[-1] > 8800


def test_dudosas_y_revision() -> None:
    resultado = reconstruir([pagina(
        linea("Título", 200, 100, alto=60), linea("Un párafo con erorres.", 200, 300,
                                                   dudosas=("párafo", "erorres.")))])[0]
    assert resultado.total_dudosas == 2
    texto, zonas = componer(resultado.bloques, resultado.dudosas, "Imagen")
    assert texto == "# Título\nUn párafo con erorres."
    assert [texto[a:b] for a, b in zonas] == ["párafo", "erorres."]
    corregido = texto.replace("párafo", "párrafo")
    movidas = mover(texto, corregido, zonas)
    assert [corregido[a:b] for a, b in movidas] == ["erorres."]
    assert mover(texto, "Al principio. " + texto, zonas)[0][0] == zonas[0][0] + 14


def test_estimacion_de_dudosas_sin_confianza() -> None:
    lineas = [[Palabra(texto, Rectangulo(200 + 200 * i, 100, 150, 30))
               for i, texto in enumerate(["casa", "c4sa", "caSa", "EEUU", "ca§a", "y"])]]
    resultado = reconstruir([pagina(*lineas)])[0]
    texto, zonas = componer(resultado.bloques, resultado.dudosas, "Imagen")
    assert [texto[a:b] for a, b in zonas] == ["c4sa", "caSa", "ca§a"]


def test_leer_texto_revisado() -> None:
    figura = Imagen(b"png")
    texto = "## Parte\n\nUn  párrafo.\n- uno\n[Figura 1]\n[Figura 1]\n[Figura 2]\n#sin espacio"
    assert leer_texto(texto, [figura]) == [
        Titulo(2, "Parte"), Parrafo("Un párrafo."), Elemento_lista(1, "uno"), figura,
        Parrafo("[Figura 2]"), Parrafo("#sin espacio")]
    assert leer_texto("Sin la marca.", [figura]) == [Parrafo("Sin la marca.")]


def test_lineas_de_tesseract() -> None:
    datos = {
        "text": ["", "Hola", "mundo", "  ", "Adiós"], "conf": [-1, 91, 40, -1, 88],
        "left": [0, 10, 80, 0, 10], "top": [0, 10, 10, 0, 60], "width": [0, 60, 70, 0, 60],
        "height": [0, 30, 30, 0, 30], "block_num": [1, 1, 1, 1, 1], "par_num": [1, 1, 1, 1, 1],
        "line_num": [0, 1, 1, 1, 2]}
    lineas = lineas_de_datos(datos)
    assert [[p.texto for p in li] for li in lineas] == [["Hola", "mundo"], ["Adiós"]]
    assert lineas[0][1].confianza == 40


def _pdf_con_escaneo(ruta: Path) -> None:
    """Página 1 con texto; página 2, solo una imagen (como un escaneo)."""
    import cv2
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    png = ruta.with_suffix(".png")
    imagen = np.full((1169, 827, 3), 255, np.uint8)
    cv2.putText(imagen, "Hola mundo", (100, 200), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 4)
    cv2.imwrite(str(png), imagen)
    lienzo = canvas.Canvas(str(ruta), pagesize=A4)
    lienzo.drawString(72, 750, "Esta primera página tiene texto de verdad.")
    lienzo.showPage()
    lienzo.drawImage(str(png), 0, 0, *A4)
    lienzo.showPage()
    lienzo.save()


def test_pdf_ofrece_las_paginas_sin_texto(tmp_path: Path) -> None:
    ruta = tmp_path / "escaneado.pdf"
    _pdf_con_escaneo(ruta)
    assert paginas_sin_texto(ruta) == [2]
    sin_ocr = leer(ruta)
    assert isinstance(sin_ocr.bloques[-1], Imagen) and sin_ocr.avisos
    falso = Falso([linea("Hola mundo reconocido.", 200, 400)])
    avances: list[tuple[int, int]] = []
    paginas = reconocer(ruta, [2], falso, seguir, lambda *a: avances.append(a))
    assert avances == [(0, 1), (1, 1)] and paginas[0].numero == 2
    con_ocr = leer(ruta, {2: paginas[0].bloques})
    assert con_ocr.bloques == [
        Parrafo("Esta primera página tiene texto de verdad."), Parrafo("Hola mundo reconocido.")]
    assert con_ocr.avisos == []


def test_cancelar_el_reconocimiento(tmp_path: Path) -> None:
    ruta = tmp_path / "escaneado.pdf"
    _pdf_con_escaneo(ruta)

    def cancelar() -> None:
        raise Cancelado

    falso = Falso([])
    with pytest.raises(Cancelado):
        reconocer(ruta, [2], falso, cancelar, lambda *a: None)
    assert falso.llamadas == 0


def _ocr_de_windows_en_castellano() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return any(codigo.startswith("es") for codigo in idiomas_instalados())
    except ErrorOcr:
        return False


@pytest.mark.skipif(not _ocr_de_windows_en_castellano(), reason="sin el OCR de Windows en castellano")
def test_pdf_escaneado_real_con_el_ocr_de_windows(tmp_path: Path) -> None:
    ruta = tmp_path / "escaneado.pdf"
    _pdf_con_escaneo(ruta)
    paginas = reconocer(ruta, paginas_sin_texto(ruta), ReconocedorWindows("es"), seguir,
                        lambda *a: None)
    texto = " ".join(b.texto for b in paginas[0].bloques if not isinstance(b, Imagen))
    assert "Hola" in texto and "mundo" in texto
