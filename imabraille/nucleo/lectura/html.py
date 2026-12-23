"""Lector de HTML con la biblioteca estándar. No descarga nada de Internet."""

import base64
import codecs
import re
from html.parser import HTMLParser
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote, unquote_to_bytes, urlsplit

from imabraille.i18n import M_
from imabraille.nucleo.braille.texto_matematico import incrustar
from imabraille.nucleo.braille.tratamiento import decodificar_texto
from imabraille.nucleo.lectura.constructor import Constructor
from imabraille.nucleo.lectura.mathml import LectorMathml, nombre_local
from imabraille.nucleo.lectura.modelo import Documento

_TITULOS = {f"h{nivel}": nivel for nivel in range(1, 7)}
_LISTAS = {"ul", "ol", "menu"}
_BLOQUES = {
    "address", "article", "aside", "blockquote", "body", "caption", "dd", "details", "div",
    "dl", "dt", "figcaption", "figure", "footer", "form", "header", "hr", "li", "main", "nav",
    "p", "pre", "section", "summary", "table", "td", "th", "tr",
}
_OMITIDOS = {"noscript", "script", "style", "svg", "template"}
_CODIFICACION = re.compile(rb"<meta[^>]*charset\s*=\s*[\"']?\s*([\w-]+)", re.IGNORECASE)


def leer(ruta: Path) -> Documento:
    """Títulos, párrafos, listas, fórmulas e imágenes incrustadas o guardadas junto al archivo."""
    analizador = _Analizador(ruta.parent)
    analizador.feed(_decodificar(ruta.read_bytes()))
    analizador.close()
    analizador.terminar_formula()
    analizador.terminar_bloque()
    return analizador.constructor.documento(analizador.titulo, ruta)


def _decodificar(datos: bytes) -> str:
    declarada = _CODIFICACION.search(datos[:2048])
    marca = datos.startswith((codecs.BOM_UTF8, codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    if declarada and not marca:
        try:
            return datos.decode(declarada.group(1).decode("ascii"))
        except (LookupError, UnicodeDecodeError):
            pass  # Declaración falsa o desconocida: se detecta como en los .txt.
    return decodificar_texto(datos)


class _Analizador(HTMLParser):
    def __init__(self, carpeta: Path) -> None:
        super().__init__()
        self.constructor = Constructor()
        self.titulo = ""
        self._carpeta = carpeta
        self._en_titulo_pagina = False
        self._omitidos = 0
        self._nivel_titulo = 0
        self._nivel_lista = 0
        self._formula: LectorMathml | None = None  # la que se está leyendo

    def terminar_bloque(self) -> None:
        self.constructor.cerrar(self._nivel_titulo, self._nivel_lista)

    def terminar_formula(self) -> None:
        """Pone en el párrafo la fórmula abierta, si la hay."""
        lector, self._formula = self._formula, None
        formula = lector and lector.formula()
        if formula:
            self.constructor.texto(incrustar(formula))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._formula is not None:
            self._formula.abrir(tag, attrs)
            return
        if tag in _OMITIDOS:
            self._omitidos += 1
        if self._omitidos:
            return
        if tag == "title":
            self._en_titulo_pagina = True
        elif nombre_local(tag) == "math":
            self._formula = LectorMathml(attrs)
        elif tag == "img":
            self._imagen(dict(attrs))
        elif tag == "br":
            self.constructor.texto(" ")
        elif tag in _TITULOS or tag in _LISTAS or tag in _BLOQUES:
            self.terminar_bloque()
            self._nivel_titulo = _TITULOS.get(tag, self._nivel_titulo)
            self._nivel_lista += tag in _LISTAS

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._formula is not None:
            self._formula.abrir(tag, attrs)
            self._formula.cerrar(tag)
            return
        # En HTML `<p/>` abre el párrafo; solo los omitidos (svg) se cierran de verdad.
        if tag not in _OMITIDOS:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self._formula is not None:
            if nombre_local(tag) == "math":
                self.terminar_formula()
            else:
                self._formula.cerrar(tag)
        elif tag in _OMITIDOS:
            self._omitidos = max(0, self._omitidos - 1)
        elif self._omitidos:
            return
        elif tag == "title":
            self._en_titulo_pagina = False
        elif tag in _TITULOS or tag in _LISTAS or tag in _BLOQUES:
            self.terminar_bloque()
            if tag in _TITULOS:
                self._nivel_titulo = 0
            elif tag in _LISTAS:
                self._nivel_lista = max(0, self._nivel_lista - 1)

    def handle_data(self, data: str) -> None:
        if self._formula is not None:
            self._formula.datos(data)
        elif self._omitidos:
            return
        elif self._en_titulo_pagina:
            self.titulo += data
        else:
            self.constructor.texto(data)

    def _imagen(self, atributos: dict[str, str | None]) -> None:
        origen = (atributos.get("src") or "").strip()
        alternativo = atributos.get("alt") or ""
        descripcion = alternativo or ("" if origen.startswith("data:") else origen)
        try:
            datos = _datos_imagen(origen, self._carpeta)
        except (OSError, ValueError):
            self.constructor.imagen_omitida(M_("no se puede leer su archivo"), descripcion)
            return
        if datos is None:
            self.constructor.imagen_omitida(
                M_("está en Internet o su ruta no es relativa al documento"), descripcion)
        else:
            self.constructor.imagen(datos, alternativo)


def _datos_imagen(origen: str, carpeta: Path) -> bytes | None:
    """Bytes de una imagen incrustada o de ruta relativa; None si está en otro sitio."""
    if origen.startswith("data:"):
        cabecera, _, contenido = origen.partition(",")
        datos = unquote_to_bytes(contenido)
        return base64.b64decode(datos) if cabecera.endswith(";base64") else datos
    partes = urlsplit(origen)
    relativa = PureWindowsPath(unquote(partes.path))
    # Con una ruta de red (`//servidor/…`) Windows enviaría las credenciales del usuario.
    if partes.scheme or partes.netloc or relativa.drive or relativa.root:
        return None
    return (carpeta / relativa).read_bytes()
