"""Lectura de PDF mínimos escritos a mano: párrafos, guiones, títulos, listas e imágenes."""

from pathlib import Path

import numpy as np

from imabraille.nucleo.imagen import decodificar_imagen
from imabraille.nucleo.lectura.carga import cargar
from imabraille.nucleo.lectura.modelo import Elemento_lista, Imagen, Parrafo, Titulo
from imabraille.nucleo.lectura.parrafos_pdf import LineaPdf, agrupar, posicion_de_imagen


def _flujo(diccionario: str, datos: bytes) -> bytes:
    return f"<< {diccionario} /Length {len(datos)} >>\nstream\n".encode() + datos + b"\nendstream"


def _linea(x: float, y: float, tamano: float, texto: str) -> str:
    escapado = texto.replace("(", r"\(").replace(")", r"\)")
    return f"BT /F1 {tamano} Tf {x} {y} Td ({escapado}) Tj ET\n"


def _pdf(ruta: Path, paginas: list[str], lado: int = 120) -> None:
    """Escribe un PDF con Helvetica (/F1) y una imagen gris cuadrada (/Im) con una raya."""
    pixeles = np.full((lado, lado), 255, np.uint8)
    pixeles[lado // 4] = 0
    ids = [5 + 2 * i for i in range(len(paginas))]
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(ids)} /Kids [{' '.join(f'{i} 0 R' for i in ids)}] >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        _flujo(f"/Type /XObject /Subtype /Image /Width {lado} /Height {lado} "
               "/ColorSpace /DeviceGray /BitsPerComponent 8", pixeles.tobytes()),
    ]
    for identificador, contenido in zip(ids, paginas):
        objetos.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {identificador + 1} "
            "0 R /Resources << /Font << /F1 3 0 R >> /XObject << /Im 4 0 R >> >> >>".encode())
        objetos.append(_flujo("", contenido.encode("cp1252")))
    datos, posiciones = b"%PDF-1.4\n", []
    for numero, objeto in enumerate(objetos, 1):
        posiciones.append(len(datos))
        datos += f"{numero} 0 obj\n".encode() + objeto + b"\nendobj\n"
    tabla = "".join(f"{posicion:010} 00000 n \n" for posicion in posiciones)
    datos += (f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n{tabla}"
              f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{len(datos)}\n"
              "%%EOF").encode()
    ruta.write_bytes(datos)


IMAGEN = "q 200 0 0 200 70 330 cm /Im Do Q\n"
PAGINA = (
    IMAGEN  # Dibujada la primera: el orden sale de su posición.
    + _linea(70, 780, 20, "El río Ñora")
    + _linea(70, 740, 12, "El primer párrafo ocupa dos líneas y tiene una pala-")
    + _linea(70, 726, 12, "bra cortada.")
    + _linea(70, 700, 12, "Segundo párrafo.")
    + _linea(70, 674, 12, "• Uno") + _linea(70, 660, 12, "• Dos")
    + _linea(70, 300, 12, "Final.")
)


def test_pdf_en_orden(tmp_path: Path) -> None:
    _pdf(tmp_path / "a.pdf", [PAGINA])
    documento = cargar(tmp_path / "a.pdf")
    assert documento.titulo == "El río Ñora"
    assert documento.avisos == []
    imagen = documento.bloques.pop(5)
    assert documento.bloques == [
        Titulo(1, "El río Ñora"),
        Parrafo("El primer párrafo ocupa dos líneas y tiene una palabra cortada."),
        Parrafo("Segundo párrafo."),
        Elemento_lista(1, "Uno"),
        Elemento_lista(1, "Dos"),
        Parrafo("Final."),
    ]
    assert isinstance(imagen, Imagen)
    pixeles = decodificar_imagen(imagen.datos, "imagen")
    assert pixeles.shape[:2] == (120, 120)
    assert pixeles[30].max() < 100 < pixeles[90].min()  # Sin girar ni voltear.


def test_tamano_de_letra_en_la_matriz(tmp_path: Path) -> None:
    lineas = [("Cabecera", 24, 780), ("Texto normal de la página.", 12, 740)]
    _pdf(tmp_path / "a.pdf", ["".join(
        f"BT /F1 1 Tf {t} 0 0 {t} 70 {y} Tm ({texto}) Tj ET\n" for texto, t, y in lineas)])
    assert cargar(tmp_path / "a.pdf").bloques == [
        Titulo(1, "Cabecera"), Parrafo("Texto normal de la página.")]


def test_paginas_sin_texto_e_imagenes_pequenas(tmp_path: Path) -> None:
    # Una página con menos de 20 caracteres también se considera sin texto.
    _pdf(tmp_path / "a.pdf", [_linea(70, 700, 12, "Hola, esta página tiene texto."), IMAGEN],
         lado=99)
    documento = cargar(tmp_path / "a.pdf")
    assert documento.bloques == [Parrafo("Hola, esta página tiene texto.")]
    assert len(documento.avisos) == 1
    assert "La página 2 no tiene texto" in documento.avisos[0]
    _pdf(tmp_path / "b.pdf", [IMAGEN, IMAGEN], lado=100)
    documento = cargar(tmp_path / "b.pdf")
    assert [type(bloque) for bloque in documento.bloques] == [Imagen, Imagen]
    assert "Las páginas 1, 2 no tienen texto" in documento.avisos[0]


def _lineas(*datos: tuple[str, float, float]) -> list[LineaPdf]:
    """Líneas de 10 puntos con letras de 5 de ancho: texto, x e y."""
    return [LineaPdf(texto, x, x + 5 * len(texto), y, 10) for texto, x, y in datos]


def _textos(lineas: list[LineaPdf]) -> list[str]:
    return [parrafo.texto for parrafo in agrupar(lineas)]


def test_guiones_que_se_conservan() -> None:
    assert _textos(_lineas(("la línea Madrid-", 0, 100), ("Barcelona y el covid-", 0, 88),
                           ("19 de ese año", 0, 76))) == [
        "la línea Madrid-Barcelona y el covid-19 de ese año"]


def test_parrafos_sin_espacio_entre_ellos() -> None:
    largo = "una línea que llega hasta el margen derecho"
    assert _textos(_lineas((largo, 0, 100), ("y acaba aquí.", 0, 88), (largo, 0, 76),
                           (largo, 15, 64), (largo, 0, 52))) == [
        f"{largo} y acaba aquí.", largo, f"{largo} {largo}"]


def test_columnas_y_vineta_separada() -> None:
    lineas = _lineas(("la frase sigue en", 0, 100), ("la columna", 0, 88),
                     ("de al lado.", 200, 100), ("•", 200, 88), ("punto", 215, 88))
    assert _textos(lineas) == ["la frase sigue en la columna de al lado.", "• punto"]


def test_imagen_en_su_columna() -> None:
    parrafos = _lineas(("uno", 0, 100), ("dos", 0, 50), ("tres", 200, 100), ("cuatro", 200, 20))
    assert posicion_de_imagen(parrafos, 200, 260, 60) == 3
    assert posicion_de_imagen(parrafos, 0, 60, 10) == 4


def test_pdf_sin_paginas_con_texto_no_da_titulo(tmp_path: Path) -> None:
    _pdf(tmp_path / "escaneado.pdf", [""])
    assert cargar(tmp_path / "escaneado.pdf").titulo == "escaneado"
