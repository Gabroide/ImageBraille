"""Manual en PDF accesible, uno por idioma: Markdown → DOCX (python-docx) → PDF etiquetado (Word).

Uso: python -m herramientas.manual_pdf

El PDF lleva etiquetas de estructura (títulos, listas, tablas con fila de cabecera), marcadores
de los títulos, el idioma del documento, su título y el texto alternativo de cada captura.
Necesita Microsoft Word. Salida: `manual/MANUAL.<idioma>.pdf`.
"""

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "manual"
LENGUAS = {"es": "es-ES", "ca": "ca-ES", "eu": "eu-ES", "gl": "gl-ES"}
PIE = {"es": "Página", "ca": "Pàgina", "eu": "Orrialdea", "gl": "Páxina"}
ANCHO_MAX_CM = 16.0
TAMANOS_TITULO = {1: 22, 2: 16, 3: 13}
COLOR_TITULO = RGBColor(0x1F, 0x38, 0x64)  # contraste de más de 10:1 sobre blanco
_SEPARADOR_TABLA = re.compile(r"^\|?\s*:?-{3,}")
_CELDA = re.compile(r"(?<!\\)\|")
_EN_LINEA = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
_IMAGEN = re.compile(r"^!\[(.*)\]\((.+)\)$")
_NUMERADO = re.compile(r"^\d+\.\s+")
_IDIOMA_CATALOGO = re.compile(rb"(/Type\s*/Catalog[^>]*?/Lang\s*\()([a-z]{2})(\))")


@dataclass(frozen=True)
class Bloque:
    """Un bloque del manual: `tipo` es titulo, parrafo, cita, lista, numerada, tabla, codigo o imagen."""

    tipo: str
    lineas: tuple[str, ...]
    nivel: int = 0  # de los títulos
    ruta: str = ""  # de las imágenes; su texto alternativo va en `lineas`


def ruta_manual(idioma: str) -> Path:
    """El Markdown de un idioma."""
    return RAIZ / ("MANUAL.md" if idioma == "es" else f"MANUAL.{idioma}.md")


def bloques(texto: str) -> list[Bloque]:
    """Divide el Markdown del manual en bloques."""
    resultado: list[Bloque] = []
    lineas = texto.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if not linea.strip():
            i += 1
        elif linea.startswith("```"):
            fin = next(j for j in range(i + 1, len(lineas)) if lineas[j].startswith("```"))
            resultado.append(Bloque("codigo", tuple(lineas[i + 1:fin])))
            i = fin + 1
        elif linea.startswith("#"):
            marcas = len(linea) - len(linea.lstrip("#"))
            resultado.append(Bloque("titulo", (linea[marcas:].strip(),), nivel=marcas))
            i += 1
        elif imagen := _IMAGEN.match(linea):
            resultado.append(Bloque("imagen", (imagen.group(1),), ruta=imagen.group(2)))
            i += 1
        else:
            i = _bloque_seguido(lineas, i, resultado)
    return resultado


def _bloque_seguido(lineas: list[str], i: int, resultado: list[Bloque]) -> int:
    """Listas, tablas y citas: líneas seguidas del mismo tipo. Devuelve la línea siguiente."""
    tipos = (("tabla", lambda t: t.startswith("|"), lambda t: t),
             ("lista", lambda t: t.startswith("- "), lambda t: t[2:]),
             ("numerada", _NUMERADO.match, lambda t: _NUMERADO.sub("", t, count=1)),
             ("cita", lambda t: t.startswith(">"), lambda t: t.lstrip("> ")))
    for tipo, es, limpiar in tipos:
        if es(lineas[i]):
            grupo = []
            while i < len(lineas) and es(lineas[i]):
                if not (tipo == "tabla" and _SEPARADOR_TABLA.match(lineas[i])):
                    grupo.append(limpiar(lineas[i]))
                i += 1
            resultado.append(Bloque(tipo, tuple(grupo)))
            return i
    resultado.append(Bloque("parrafo", (lineas[i],)))
    return i + 1


def celdas(fila: str) -> list[str]:
    """Celdas de una fila de tabla, con «\\|» como barra literal."""
    partes = _CELDA.split(fila.strip())
    return [p.strip().replace("\\|", "|") for p in partes[1:-1]]


def _texto(parrafo: Paragraph, texto: str) -> None:
    """Añade el texto con negrita (`**`) y código (`` ` ``)."""
    for trozo in _EN_LINEA.split(texto):
        if trozo.startswith("**") and trozo.endswith("**") and len(trozo) > 4:
            parrafo.add_run(trozo[2:-2]).bold = True
        elif trozo.startswith("`") and trozo.endswith("`") and len(trozo) > 2:
            parrafo.add_run(trozo[1:-1]).font.name = "Consolas"
        elif trozo:
            parrafo.add_run(trozo)


def _numeracion_nueva(documento: docx.document.Document) -> int:
    """Una numeración que empieza en 1, con el formato del estilo de lista numerada."""
    numeracion = documento.part.numbering_part.element
    del_estilo = documento.styles["List Number"].element.pPr.numPr.numId.val
    abstracta = numeracion.num_having_numId(del_estilo).abstractNumId.val
    nueva = numeracion.add_num(abstracta)
    nueva.add_lvlOverride(ilvl=0).add_startOverride(1)
    return nueva.numId


def _cabecera_repetida(fila: object) -> None:
    """Marca la fila como cabecera: Word la etiqueta como celdas de encabezado."""
    propiedades = fila._tr.get_or_add_trPr()  # type: ignore[attr-defined]
    cabecera = OxmlElement("w:tblHeader")
    cabecera.set(qn("w:val"), "true")
    propiedades.append(cabecera)


def _anadir(documento: docx.document.Document, bloque: Bloque, base: Path) -> None:
    if bloque.tipo == "titulo":
        documento.add_heading(bloque.lineas[0], level=bloque.nivel)
    elif bloque.tipo == "parrafo":
        _texto(documento.add_paragraph(), bloque.lineas[0])
    elif bloque.tipo == "cita":
        parrafo = documento.add_paragraph()
        parrafo.paragraph_format.left_indent = Cm(1)
        _texto(parrafo, " ".join(bloque.lineas))
    elif bloque.tipo == "lista":
        for elemento in bloque.lineas:
            _texto(documento.add_paragraph(style="List Bullet"), elemento)
    elif bloque.tipo == "numerada":
        numero = _numeracion_nueva(documento)
        for elemento in bloque.lineas:
            parrafo = documento.add_paragraph(style="List Number")
            parrafo._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = numero
            _texto(parrafo, elemento)
    elif bloque.tipo == "codigo":
        parrafo = documento.add_paragraph(style="Código")
        for n, linea in enumerate(bloque.lineas):
            if n:
                parrafo.add_run().add_break(WD_BREAK.LINE)
            parrafo.add_run(linea)
    elif bloque.tipo == "tabla":
        _tabla(documento, [celdas(fila) for fila in bloque.lineas])
    elif bloque.tipo == "imagen":
        _imagen(documento, base / bloque.ruta, bloque.lineas[0])


def _tabla(documento: docx.document.Document, filas: list[list[str]]) -> None:
    tabla = documento.add_table(rows=len(filas), cols=len(filas[0]))
    tabla.style = "Table Grid"
    for fila, textos in zip(tabla.rows, filas, strict=True):
        for celda, texto in zip(fila.cells, textos, strict=True):
            _texto(celda.paragraphs[0], texto)
    for celda in tabla.rows[0].cells:
        for trozo in celda.paragraphs[0].runs:
            trozo.bold = True
    _cabecera_repetida(tabla.rows[0])
    documento.add_paragraph()


def _imagen(documento: docx.document.Document, ruta: Path, alternativo: str) -> None:
    import cv2

    ancho_px = cv2.imread(str(ruta)).shape[1]
    ancho = Cm(min(ANCHO_MAX_CM, ancho_px / 96 * 2.54 * 0.75))
    documento.add_picture(str(ruta), width=ancho)
    propiedades = documento.inline_shapes[-1]._inline.docPr
    propiedades.set("descr", alternativo)
    propiedades.set("title", "")


def _preparar(documento: docx.document.Document, idioma: str, titulo: str) -> None:
    """Idioma, título, letra, estilo de código, márgenes y número de página."""
    lengua = LENGUAS[idioma]
    por_defecto = documento.styles.element.xpath("w:docDefaults/w:rPrDefault/w:rPr")[0]
    for etiqueta in por_defecto.findall(qn("w:lang")):
        etiqueta.set(qn("w:val"), lengua)
    documento.core_properties.title = titulo
    documento.core_properties.language = lengua
    documento.core_properties.author = "ImaBraille"
    documento.styles["Normal"].font.name = "Verdana"
    documento.styles["Normal"].font.size = Pt(11)
    for nivel, tamano in TAMANOS_TITULO.items():
        estilo = documento.styles[f"Heading {nivel}"]
        estilo.font.size = Pt(tamano)
        estilo.font.italic = False
        estilo.font.color.rgb = COLOR_TITULO
        estilo.paragraph_format.space_before = Pt(tamano)
    codigo = documento.styles.add_style("Código", 1)
    codigo.base_style = documento.styles["Normal"]
    codigo.font.name = "Consolas"
    codigo.font.size = Pt(9.5)
    for seccion in documento.sections:
        seccion.page_width, seccion.page_height = Cm(21), Cm(29.7)
        seccion.left_margin = seccion.right_margin = Cm(2.5)
        pie = seccion.footer.paragraphs[0]
        pie.add_run(f"{titulo} · {PIE[idioma]} ")
        _campo(pie, "PAGE")


def _campo(parrafo: Paragraph, instruccion: str) -> None:
    """Campo de Word (número de página)."""
    for tipo, texto in (("begin", None), (None, instruccion), ("separate", None), ("end", None)):
        trozo = parrafo.add_run()
        if tipo:
            marca = OxmlElement("w:fldChar")
            marca.set(qn("w:fldCharType"), tipo)
            trozo._r.append(marca)
        else:
            orden = OxmlElement("w:instrText")
            orden.set(qn("xml:space"), "preserve")
            orden.text = f" {texto} "
            trozo._r.append(orden)


def crear_docx(idioma: str, destino: Path) -> None:
    """El manual de un idioma en DOCX."""
    lista = bloques(ruta_manual(idioma).read_text(encoding="utf-8"))
    documento = docx.Document()
    _preparar(documento, idioma, lista[0].lineas[0])
    for bloque in lista:
        _anadir(documento, bloque, RAIZ)
    documento.save(str(destino))


def exportar(word: object, origen: Path, destino: Path) -> None:
    """PDF etiquetado, con marcadores de los títulos y las propiedades del documento."""
    abierto = word.Documents.Open(str(origen), ReadOnly=True)  # type: ignore[attr-defined]
    try:
        abierto.ExportAsFixedFormat(
            OutputFileName=str(destino), ExportFormat=17, OpenAfterExport=False, OptimizeFor=0,
            Range=0, Item=0, IncludeDocProps=True, KeepIRM=True, CreateBookmarks=1,
            DocStructureTags=True, BitmapMissingFonts=True, UseISO19005_1=False)
    finally:
        abierto.Close(False)


def fijar_idioma(ruta: Path, idioma: str) -> None:
    """Pone el idioma del documento en el catálogo del PDF.

    Word escribe ahí el de su propia interfaz. Los códigos miden lo mismo (dos letras), así que
    no se mueve ningún byte y la tabla de referencias sigue valiendo.
    """
    datos = ruta.read_bytes()
    nuevos, cambios = _IDIOMA_CATALOGO.subn(
        lambda m: m.group(1) + idioma.encode("ascii") + m.group(3), datos, count=1)
    if cambios != 1 or len(nuevos) != len(datos):
        raise RuntimeError(f"No se encuentra el idioma del catálogo en {ruta}.")
    ruta.write_bytes(nuevos)


def main() -> None:
    import win32com.client

    SALIDA.mkdir(exist_ok=True)
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        with tempfile.TemporaryDirectory() as temporal:
            for idioma in LENGUAS:
                origen = Path(temporal) / f"MANUAL.{idioma}.docx"
                crear_docx(idioma, origen)
                exportar(word, origen, SALIDA / f"MANUAL.{idioma}.pdf")
                fijar_idioma(SALIDA / f"MANUAL.{idioma}.pdf", idioma)
                print(f"{idioma}: {SALIDA / f'MANUAL.{idioma}.pdf'}")
    finally:
        word.Quit()


if __name__ == "__main__":
    main()
