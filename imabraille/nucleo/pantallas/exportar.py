"""Archivos para las pantallas táctiles: PNG con un cuadro por pin y eBraille 1.0 (DAISY)."""

import io
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4
from xml.etree import ElementTree as ET

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.celdas import MATEMATICA, a_unicode
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import Bloque, Estilo
from imabraille.nucleo.imagen import codificar_png
from imabraille.nucleo.malla import MallaPuntos

_CARPETA = "ebraille/"
_XHTML, _TIPO_XHTML = "http://www.w3.org/1999/xhtml", "application/xhtml+xml"
_TIPO_OPF = "application/oebps-package+xml"
# Nombres del registro de códigos braille de DAISY. No tiene ni euskera ni gallego, cuyas tablas
# son hoy la española.
_SISTEMAS = {
    Tabla.ESPANOL_CONTRAIDO: "Spanish grade2", Tabla.CATALAN: "Catalan grade1"}
_SISTEMA_ESPANOL = "Spanish grade1"


class ErrorExportacion(ValueError):
    """Faltan datos para el archivo."""


@dataclass(frozen=True)
class DatosEbraille:
    """Metadatos obligatorios. `completa`: si está todo el trabajo original."""

    titulo: str
    autor: str
    productor: str
    tabla: Tabla = Tabla.ESPANOL
    completa: bool = True
    momento: datetime = field(default_factory=lambda: datetime.now(UTC))
    identificador: str = field(default_factory=lambda: uuid4().urn)

    def __post_init__(self) -> None:
        if not all(texto.strip() for texto in (self.titulo, self.autor, self.productor)):
            raise ErrorExportacion(M_("Un archivo eBraille necesita título, autor y productor."))


def a_png(malla: MallaPuntos, pixeles_por_pin: int = 1) -> bytes:
    """Un cuadro negro por pin levantado, sobre blanco y sin suavizado."""
    pixeles = np.where(malla.matriz, 0, 255).astype(np.uint8)
    return codificar_png(np.kron(pixeles, np.ones((pixeles_por_pin,) * 2, np.uint8)))


def a_ebraille(
    datos: DatosEbraille, partes: Sequence[Bloque | MallaPuntos], pixeles_por_pin: int = 1
) -> bytes:
    """Textos en braille y gráficos en su orden. Lanza `ErrorTraduccion`.

    El dispositivo reparte el texto en sus líneas, y cada gráfico es un PNG como el de `a_png`.
    """
    titulo = _braille(Traductor().a_braille(datos.titulo, datos.tabla))
    mallas = [parte for parte in partes if isinstance(parte, MallaPuntos)]
    imagenes = {
        f"grafico-{n}.png": a_png(malla, pixeles_por_pin) for n, malla in enumerate(mallas, 1)}
    archivos = {
        "META-INF/container.xml": _contenedor(),
        "package.opf": _paquete(datos, list(imagenes)),
        "index.html": _indice(datos, titulo),
        f"{_CARPETA}contenido.html": _contenido(datos, titulo, partes, pixeles_por_pin),
        **{_CARPETA + nombre: imagen for nombre, imagen in imagenes.items()},
    }
    salida = io.BytesIO()
    fecha = datos.momento.timetuple()[:6]
    with zipfile.ZipFile(salida, "w") as archivo:
        # Debe ser el primero y estar sin comprimir.
        archivo.writestr(zipfile.ZipInfo("mimetype", fecha), "application/epub+zip")
        for nombre, contenido in archivos.items():
            archivo.writestr(
                zipfile.ZipInfo(nombre, fecha), contenido, zipfile.ZIP_DEFLATED)
    return salida.getvalue()


def _braille(mascaras: Sequence[int]) -> str:
    """Con espacios normales, para que el dispositivo pueda partir las líneas."""
    celdas = (mascara & ~MATEMATICA for mascara in mascaras)
    return " ".join(a_unicode(celdas).replace("\u2800", " ").split())


def _poner(padre: ET.Element, etiqueta: str, texto: str = "", **atributos: str) -> ET.Element:
    hijo = ET.SubElement(padre, etiqueta, atributos)
    hijo.text = texto or None
    return hijo


def _xml(raiz: ET.Element) -> bytes:
    return ET.tostring(raiz, encoding="utf-8", xml_declaration=True)


def _contenedor() -> bytes:
    raiz = ET.Element(
        "container", version="1.0", xmlns="urn:oasis:names:tc:opendocument:xmlns:container")
    archivos = _poner(raiz, "rootfiles")
    _poner(archivos, "rootfile", **{"full-path": "package.opf", "media-type": _TIPO_OPF})
    return _xml(raiz)


def _paquete(datos: DatosEbraille, imagenes: list[str]) -> bytes:
    raiz = ET.Element("package", {
        "xmlns": "http://www.idpf.org/2007/opf", "version": "3.0", "unique-identifier": "uid",
        "xml:lang": datos.tabla.idioma})
    metadatos = _poner(raiz, "metadata", **{"xmlns:dc": "http://purl.org/dc/elements/1.1/"})
    _poner(metadatos, "dc:identifier", datos.identificador, id="uid")
    momento = datos.momento.astimezone(UTC)
    for nombre, valor in (
        ("title", datos.titulo), ("creator", datos.autor), ("format", "eBraille 1.0"),
        ("language", _idioma(datos)), ("date", f"{momento:%Y-%m-%d}"),
    ):
        _poner(metadatos, f"dc:{nombre}", valor)
    for propiedad, valor in (
        ("dcterms:dateCopyrighted", f"{momento:%Y}"),
        ("dcterms:modified", f"{momento:%Y-%m-%dT%H:%M:%SZ}"),
        ("a11y:brailleCellType", "6"),
        ("a11y:brailleSystem", _SISTEMAS.get(datos.tabla, _SISTEMA_ESPANOL)),
        ("a11y:completeTranscription", "true" if datos.completa else "false"),
        ("a11y:producer", datos.productor),
        ("a11y:tactileGraphics", "PNG" if imagenes else "none"),
    ):
        _poner(metadatos, "meta", valor, property=propiedad)
    recursos = _poner(raiz, "manifest")
    for identificador, ruta, tipo, mas in (
        ("nav", "index.html", _TIPO_XHTML, {"properties": "nav"}),
        ("contenido", f"{_CARPETA}contenido.html", _TIPO_XHTML, {}),
        *((f"imagen-{n}", _CARPETA + nombre, "image/png", {})
          for n, nombre in enumerate(imagenes, 1)),
    ):
        _poner(recursos, "item", id=identificador, href=ruta, **{"media-type": tipo}, **mas)
    _poner(_poner(raiz, "spine"), "itemref", idref="contenido")
    return _xml(raiz)


def _idioma(datos: DatosEbraille) -> str:
    return f"{datos.tabla.idioma}-Brai"


def _pagina(datos: DatosEbraille, titulo: str) -> tuple[ET.Element, ET.Element, ET.Element]:
    """Documento XHTML, su cabecera y su cuerpo."""
    raiz = ET.Element("html", {
        "xmlns": _XHTML, "xmlns:epub": "http://www.idpf.org/2007/ops",
        "lang": _idioma(datos), "xml:lang": _idioma(datos)})
    cabecera = _poner(raiz, "head")
    _poner(cabecera, "title", titulo)
    return raiz, cabecera, _poner(raiz, "body")


def _indice(datos: DatosEbraille, titulo: str) -> bytes:
    raiz, cabecera, cuerpo = _pagina(datos, titulo)
    _poner(cabecera, "link", rel="publication", href="package.opf", type=_TIPO_OPF)
    indice = _poner(cuerpo, "nav", **{"epub:type": "toc", "role": "doc-toc"})
    elemento = _poner(_poner(indice, "ol"), "li")
    _poner(elemento, "a", titulo, href=f"{_CARPETA}contenido.html")
    return _xml(raiz)


def _contenido(
    datos: DatosEbraille, titulo: str, partes: Sequence[Bloque | MallaPuntos], pixeles_por_pin: int
) -> bytes:
    raiz, _, cuerpo = _pagina(datos, titulo)
    lista, numero = None, 0
    for parte in partes:
        if isinstance(parte, MallaPuntos):
            lista, numero = None, numero + 1
            _poner(
                _poner(cuerpo, "p"), "img", src=f"grafico-{numero}.png", alt=titulo,
                width=str(parte.columnas * pixeles_por_pin),
                height=str(parte.filas * pixeles_por_pin))
        elif parte.estilo is Estilo.LISTA:
            if lista is None:
                lista = _poner(cuerpo, "ul", style="list-style-type:none")
            _poner(lista, "li", _braille(parte.mascaras))
        else:
            lista = None
            _poner(cuerpo, "h1" if parte.estilo is Estilo.TITULO else "p", _braille(parte.mascaras))
    return _xml(raiz)
