"""Lector de Word (.docx) con python-docx."""

import re
from collections.abc import Iterator
from pathlib import Path

from docx import Document as abrir
from docx.document import Document as DocumentoWord
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from imabraille.i18n import M_
from imabraille.nucleo.lectura.constructor import AVISO_NOTAS, Constructor
from imabraille.nucleo.lectura.modelo import Documento, ErrorDocumento

_COPIA_ANTIGUA = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
_IMAGEN_VML = "{urn:schemas-microsoft-com:vml}imagedata"
_PARRAFO = qn("w:p")
# Propiedades, texto movido a otro sitio y copias para versiones antiguas de Word.
_OMITIDOS = {qn("w:pPr"), qn("w:rPr"), qn("w:moveFrom"), _COPIA_ANTIGUA, _PARRAFO}
_ESPACIOS = {qn("w:tab"), qn("w:br"), qn("w:cr")}
_NOTAS = {qn("w:footnoteReference"), qn("w:endnoteReference")}
_OLE = b"\xd0\xcf\x11\xe0"


def leer(ruta: Path) -> Documento:
    """Párrafos e imágenes en orden, también los de tablas y cuadros de texto."""
    with ruta.open("rb") as archivo:
        if archivo.read(4) == _OLE:
            raise ErrorDocumento(M_(
                "«{nombre}» tiene contraseña o es de una versión antigua de Word. "
                "Ábralo en Word y guárdelo como .docx sin contraseña.", nombre=ruta.name))
    word = abrir(str(ruta))
    constructor = Constructor()
    for elemento in word.element.body.iter(_PARRAFO):
        if next(elemento.iterancestors(_COPIA_ANTIGUA), None) is not None:
            continue
        _recorrer(elemento, elemento, word, constructor)
        constructor.cerrar(*_niveles(Paragraph(elemento, word)))
    return constructor.documento(word.core_properties.title, ruta)


def _recorrer(nodo, parrafo, word: DocumentoWord, constructor: Constructor) -> None:
    """Añade el texto y las imágenes del nodo, sin entrar en los párrafos anidados."""
    for hijo in nodo:
        if hijo.tag in _OMITIDOS:
            continue
        if hijo.tag == qn("w:t"):
            constructor.texto(hijo.text or "")
        elif hijo.tag in _ESPACIOS:
            constructor.texto(" ")
        elif hijo.tag == qn("w:noBreakHyphen"):
            constructor.texto("-")
        elif hijo.tag in _NOTAS:
            constructor.avisar(AVISO_NOTAS)
        elif hijo.tag == qn("w:drawing"):
            _dibujo(hijo, parrafo, word, constructor)
        elif hijo.tag == _IMAGEN_VML:
            alternativo = hijo.getparent().get("alt", "")
            _imagen(hijo.get(qn("r:id")), alternativo, word, constructor)
        else:
            _recorrer(hijo, parrafo, word, constructor)


def _dibujo(dibujo, parrafo, word: DocumentoWord, constructor: Constructor) -> None:
    propiedades = next(dibujo.iter(qn("wp:docPr")), None)
    general = "" if propiedades is None else propiedades.get("descr", "")
    for mapa in dibujo.iter(qn("a:blip")):
        # Las imágenes de un cuadro de texto salen con su propio párrafo.
        if next(mapa.iterancestors(_PARRAFO)) is not parrafo:
            continue
        marco = next(mapa.iterancestors(qn("pic:pic")), None)
        propio = None if marco is None else next(marco.iter(qn("pic:cNvPr")), None)
        alternativo = general or ("" if propio is None else propio.get("descr", ""))
        _imagen(mapa.get(qn("r:embed")), alternativo, word, constructor)


def _imagen(
    relacion: str | None, alternativo: str, word: DocumentoWord, constructor: Constructor
) -> None:
    parte = word.part.related_parts.get(relacion) if relacion else None
    if parte is None:
        constructor.imagen_omitida(M_("no está dentro del documento"), alternativo)
    else:
        constructor.imagen(parte.blob, alternativo)


def _niveles(parrafo: Paragraph) -> tuple[int, int]:
    """Nivel de título y de lista del párrafo; 0 si no lo es."""
    estilos = list(_cadena_estilos(parrafo))
    propiedades = [parrafo._p.pPr, *(e.element.find(qn("w:pPr")) for e in estilos)]
    nombres = [estilo.name or "" for estilo in estilos]
    titulo = _nivel_titulo(propiedades, nombres)
    return titulo, 0 if titulo else _nivel_lista(propiedades, nombres)


def _cadena_estilos(parrafo: Paragraph) -> Iterator:
    """Estilo del párrafo y los estilos de los que hereda."""
    estilo, vistos = parrafo.style, set()
    while estilo is not None and estilo.style_id not in vistos:
        vistos.add(estilo.style_id)
        yield estilo
        estilo = estilo.base_style


def _valor(propiedades: list, ruta: str) -> int | None:
    """Primer valor definido, del propio párrafo al estilo más general."""
    for grupo in propiedades:
        elemento = None if grupo is None else grupo.find(ruta)
        if elemento is not None:
            return int(elemento.get(qn("w:val")))
    return None


def _nivel_titulo(propiedades: list, nombres: list[str]) -> int:
    esquema = _valor(propiedades, qn("w:outlineLvl"))
    if esquema is not None:
        return esquema + 1 if esquema < 9 else 0  # 9 es «texto independiente».
    for nombre in nombres:
        if encontrado := re.fullmatch(r"heading (\d)", nombre, re.IGNORECASE):
            return int(encontrado.group(1))
        if nombre in ("Title", "Subtitle"):
            return 1 if nombre == "Title" else 2
    return 0


def _nivel_lista(propiedades: list, nombres: list[str]) -> int:
    # numId 0 quita la numeración que venía del estilo.
    if not _valor(propiedades, f"{qn('w:numPr')}/{qn('w:numId')}"):
        return 0
    nivel = _valor(propiedades, f"{qn('w:numPr')}/{qn('w:ilvl')}")
    if nivel is not None:
        return nivel + 1
    # «List Bullet 2» indica el nivel solo en el nombre.
    encontrado = re.fullmatch(r"List \w+ (\d)", nombres[0]) if nombres else None
    return int(encontrado.group(1)) if encontrado else 1
