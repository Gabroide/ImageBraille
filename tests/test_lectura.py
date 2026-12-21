"""Lectura de DOCX, ODT, TXT y HTML creados por el propio test, y errores de `cargar`."""

import base64
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from docx import Document as DocumentoWord
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from odf import dc, draw, style, svg, text
from odf.opendocument import OpenDocumentText

from imabraille.nucleo.lectura.carga import cargar
from imabraille.nucleo.lectura.constructor import AVISO_NOTAS
from imabraille.nucleo.lectura.modelo import (
    Elemento_lista,
    ErrorDocumento,
    Imagen,
    Parrafo,
    Titulo,
)


def _png() -> bytes:
    imagen = np.full((120, 160, 3), 255, np.uint8)
    imagen[60, 20:140] = 0
    return cv2.imencode(".png", imagen)[1].tobytes()


PNG = _png()
TEXTOS = [
    Titulo(1, "El río Ñora"),
    Parrafo("Primer párrafo, con «tildes»."),
    Parrafo("Segundo párrafo."),
    Elemento_lista(1, "Uno"),
    Elemento_lista(2, "Dentro"),
]
BLOQUES = [*TEXTOS, Imagen(PNG, "Mapa del río"), Parrafo("Final.")]


# --- DOCX ---

def _imagen_word(word, alternativo: str = ""):
    word.add_picture(BytesIO(PNG))
    parrafo = word.paragraphs[-1]
    next(parrafo._p.iter(qn("wp:docPr"))).set("descr", alternativo)
    return parrafo


def test_docx_en_orden(tmp_path: Path) -> None:
    word = DocumentoWord()
    word.core_properties.title = "Ríos"
    word.add_heading("El río Ñora", 1)
    word.add_paragraph("Primer párrafo, ").add_run("con «tildes».").bold = True
    word.add_paragraph("Segundo párrafo.")
    word.add_paragraph("Uno", style="List Bullet")
    word.add_paragraph("Dentro", style="List Bullet 2")
    _imagen_word(word, "Mapa del río")
    word.add_paragraph("Final.")
    word.save(tmp_path / "ríos.docx")
    documento = cargar(tmp_path / "ríos.docx")
    assert documento.titulo == "Ríos"
    assert documento.bloques == BLOQUES
    assert documento.avisos == []


def test_docx_imagen_dentro_del_parrafo_y_tabla(tmp_path: Path) -> None:
    word = DocumentoWord()
    parrafo = word.add_paragraph("Antes")
    parrafo.add_run().add_picture(BytesIO(PNG))
    parrafo.add_run("después")
    word.add_table(1, 2).cell(0, 1).text = "Celda"
    word.add_paragraph("Fin")
    word.save(tmp_path / "a.docx")
    assert cargar(tmp_path / "a.docx").bloques == [
        Parrafo("Antes"), Imagen(PNG), Parrafo("después"), Parrafo("Celda"), Parrafo("Fin")]


def test_docx_titulos_heredados_cuadros_y_notas(tmp_path: Path) -> None:
    word = DocumentoWord()
    propio = word.styles.add_style("Mi título", 1)
    propio.base_style = word.styles["Heading 2"]
    word.add_paragraph("Heredado", style="Mi título")
    cuadro = (
        '<mc:{0} xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:p><w:r><w:t>En cuadro</w:t></w:r></w:p></mc:{0}>"
    )
    tramo = word.add_paragraph("Con nota").add_run()
    tramo._r.append(OxmlElement("w:footnoteReference"))
    tramo._r.append(parse_xml(cuadro.format("Choice")))
    tramo._r.append(parse_xml(cuadro.format("Fallback")))
    word.save(tmp_path / "a.docx")
    documento = cargar(tmp_path / "a.docx")
    assert documento.bloques == [Titulo(2, "Heredado"), Parrafo("Con nota"), Parrafo("En cuadro")]
    assert documento.avisos == [AVISO_NOTAS]


# --- ODT ---

def _marco_odt(odt, alternativo: str):
    marco = draw.Frame(width="4cm", height="3cm")
    marco.addElement(draw.Image(href=odt.addPictureFromString(PNG, "image/png")))
    marco.addElement(svg.Desc(text=alternativo))
    return marco


def test_odt_en_orden(tmp_path: Path) -> None:
    odt = OpenDocumentText()
    odt.meta.addElement(dc.Title(text="Ríos"))
    odt.text.addElement(text.H(outlinelevel=1, text="El río Ñora"))
    parrafo = text.P(text="Primer")
    parrafo.addElement(text.S(c=3))
    parrafo.addElement(text.Span(text="párrafo, con «tildes»."))
    odt.text.addElement(parrafo)
    odt.text.addElement(text.P(text="Segundo párrafo."))
    exterior, interior = text.List(), text.List()
    elemento, anidado = text.ListItem(), text.ListItem()
    elemento.addElement(text.P(text="Uno"))
    anidado.addElement(text.P(text="Dentro"))
    interior.addElement(anidado)
    elemento.addElement(interior)
    exterior.addElement(elemento)
    odt.text.addElement(exterior)
    con_imagen = text.P()
    con_imagen.addElement(_marco_odt(odt, "Mapa del río"))
    odt.text.addElement(con_imagen)
    odt.text.addElement(text.P(text="Final."))
    odt.save(str(tmp_path / "ríos.odt"))
    documento = cargar(tmp_path / "ríos.odt")
    assert documento.titulo == "Ríos"
    assert documento.bloques == BLOQUES


def test_odt_cuadro_con_pie_de_imagen_y_estilo_de_titulo(tmp_path: Path) -> None:
    odt = OpenDocumentText()
    odt.automaticstyles.addElement(
        style.Style(name="P1", family="paragraph", parentstylename="Title"))
    odt.styles.addElement(style.Style(name="Title", family="paragraph"))
    odt.text.addElement(text.P(stylename="P1", text="Portada"))
    pie = text.P()
    pie.addElement(_marco_odt(odt, "Mapa"))
    pie.addText("Figura: el mapa")
    cuadro = draw.TextBox()
    cuadro.addElement(pie)
    marco = draw.Frame()
    marco.addElement(cuadro)
    parrafo = text.P()
    parrafo.addElement(marco)
    parrafo.addText("Texto")
    odt.text.addElement(parrafo)
    odt.save(str(tmp_path / "a.odt"))
    documento = cargar(tmp_path / "a.odt")
    assert documento.titulo == "Portada"
    assert documento.bloques == [
        Titulo(1, "Portada"), Parrafo("Texto"), Imagen(PNG, "Mapa"), Parrafo("Figura: el mapa")]


# --- TXT ---

@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "cp1252"])
def test_txt(tmp_path: Path, codificacion: str) -> None:
    contenido = "Primera línea\r\ny su final.\r\n  \r\nOtro párrafo:\r\n- uno\r\n  sigue\r\n2. dos\r\n"
    (tmp_path / "año.txt").write_bytes(contenido.encode(codificacion))
    documento = cargar(tmp_path / "año.txt")
    assert documento.titulo == "año"
    assert documento.bloques == [
        Parrafo("Primera línea y su final."), Parrafo("Otro párrafo:"),
        Elemento_lista(1, "uno sigue"), Elemento_lista(1, "2. dos")]


# --- HTML ---

def _html(cuerpo: str) -> str:
    return f"<html><head><title>Ríos</title><style>p {{}}</style></head><body>{cuerpo}</body></html>"


@pytest.mark.parametrize("incrustada", [True, False])
def test_html_en_orden(tmp_path: Path, incrustada: bool) -> None:
    (tmp_path / "el mapa.png").write_bytes(PNG)
    origen = f"data:image/png;base64,{base64.b64encode(PNG).decode()}" if incrustada else "el%20mapa.png"
    (tmp_path / "a.html").write_text(_html(
        "<h1>El río <em>Ñora</em></h1>\n<p>Primer párrafo,<br>con &laquo;tildes&raquo;.\n"
        "<p>Segundo\n párrafo.</p><script>var x = '<p>no</p>';</script>"
        "<ul><li>Uno<ul><li>Dentro</ul></ul>"
        f"<img src='{origen}' alt='Mapa del río'><div>Final.</div>"), encoding="utf-8")
    documento = cargar(tmp_path / "a.html")
    assert documento.titulo == "Ríos"
    assert documento.bloques == BLOQUES
    assert documento.avisos == []


def test_html_respeta_la_codificacion_declarada(tmp_path: Path) -> None:
    datos = '<meta charset="iso-8859-2"><p>Łódź</p>'.encode("iso-8859-2")
    (tmp_path / "a.htm").write_bytes(datos)
    assert cargar(tmp_path / "a.htm").bloques == [Parrafo("Łódź")]


@pytest.mark.parametrize("origen", [
    "https://example.com/a.png", "//servidor/a.png", r"\\servidor\a.png", "file:///C:/a.png",
    "C:/a.png", "no_existe.png", "data:image/png;base64,AAAA", "data:image/png;base64,A",
])
def test_html_imagen_que_no_se_carga(tmp_path: Path, origen: str) -> None:
    (tmp_path / "a.html").write_text(f"<p>Texto<img alt='Foto' src='{origen}'>", encoding="utf-8")
    documento = cargar(tmp_path / "a.html")
    assert documento.bloques == [Parrafo("Texto")]
    assert len(documento.avisos) == 1
    assert "«Foto» no se ha cargado" in documento.avisos[0]


# --- Errores ---

@pytest.mark.parametrize("nombre", ["a.docx", "a.odt", "a.pdf"])
def test_archivo_danado(tmp_path: Path, nombre: str) -> None:
    (tmp_path / nombre).write_bytes(b"esto no es un documento")
    with pytest.raises(ErrorDocumento, match="dañado"):
        cargar(tmp_path / nombre)


@pytest.mark.parametrize("nombre", ["a.docx", "a.odt", "a.pdf", "a.txt", "a.html"])
def test_archivo_que_no_existe(tmp_path: Path, nombre: str) -> None:
    with pytest.raises(ErrorDocumento, match="no existe"):
        cargar(tmp_path / nombre)


def test_word_antiguo_o_con_contrasena(tmp_path: Path) -> None:
    (tmp_path / "a.docx").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    with pytest.raises(ErrorDocumento, match="contraseña"):
        cargar(tmp_path / "a.docx")


def test_extension_no_admitida() -> None:
    with pytest.raises(ErrorDocumento, match=r"\.docx"):
        cargar("carta.doc")


def test_documento_vacio_avisa(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_bytes(b"")
    documento = cargar(tmp_path / "a.txt")
    assert documento.bloques == []
    assert documento.avisos == ["El documento no tiene texto ni imágenes."]
