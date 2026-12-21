"""Lector de OpenDocument (.odt) con odfpy."""

from pathlib import Path
from zipfile import ZipFile

from odf.element import Element, Node
from odf.namespaces import DCNS, DRAWNS, OFFICENS, STYLENS, SVGNS, TEXTNS, XLINKNS
from odf.opendocument import load

from imabraille.i18n import M_
from imabraille.nucleo.lectura.constructor import AVISO_NOTAS, Constructor
from imabraille.nucleo.lectura.modelo import Documento, ErrorDocumento

_TITULO, _PARRAFO, _LISTA = (TEXTNS, "h"), (TEXTNS, "p"), (TEXTNS, "list")
_MARCO, _CUADRO, _IMAGEN = (DRAWNS, "frame"), (DRAWNS, "text-box"), (DRAWNS, "image")
_OMITIDOS = {
    (TEXTNS, "tracked-changes"), (OFFICENS, "annotation"), (SVGNS, "title"), (SVGNS, "desc"),
}
_ESPACIOS = {(TEXTNS, "s"), (TEXTNS, "tab"), (TEXTNS, "line-break")}
_ESTILOS_TITULO = {"Title": 1, "Subtitle": 2}


def leer(ruta: Path) -> Documento:
    """Párrafos e imágenes en orden, también los de tablas, secciones y cuadros de texto."""
    with ZipFile(ruta) as paquete:
        if b"encryption-data" in paquete.read("META-INF/manifest.xml"):
            raise ErrorDocumento(M_(
                "«{nombre}» tiene contraseña. Ábralo en su programa y guárdelo sin ella.",
                nombre=ruta.name))
        odt = load(str(ruta))
        lector = _Lector(paquete, _estilos_superiores(odt))
        lector.recorrer(odt.text, 0)
    titulos = (nodo for nodo in _elementos(odt.meta) if nodo.qname == (DCNS, "title"))
    return lector.constructor.documento(_texto(next(titulos, None)), ruta)


class _Lector:
    def __init__(self, paquete: ZipFile, estilos: dict[str, str | None]) -> None:
        self.constructor = Constructor()
        self._paquete = paquete
        self._estilos = estilos

    def recorrer(self, nodo: Element, lista: int) -> None:
        """Lee los párrafos que hay dentro; `lista` es el nivel de lista en que está."""
        for hijo in _elementos(nodo):
            if hijo.qname in _OMITIDOS:
                continue
            if hijo.qname in (_TITULO, _PARRAFO, _MARCO):
                self._parrafo(hijo, lista)
            else:
                self.recorrer(hijo, lista + (hijo.qname == _LISTA))

    def _parrafo(self, parrafo: Element, lista: int) -> None:
        cuadros: list[Element] = []
        if parrafo.qname == _MARCO:
            self._marco(parrafo, cuadros)
        else:
            self._contenido(parrafo, cuadros)
        titulo = self._nivel_titulo(parrafo)
        self.constructor.cerrar(titulo, 0 if titulo else lista)
        for cuadro in cuadros:
            self.recorrer(cuadro, 0)

    def _contenido(self, nodo: Element, cuadros: list[Element]) -> None:
        """Añade texto e imágenes al párrafo y aparta los cuadros de texto para después."""
        for hijo in nodo.childNodes:
            if hijo.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE):
                self.constructor.texto(hijo.data)
            elif hijo.qname in _OMITIDOS:
                continue
            elif hijo.qname in _ESPACIOS:
                self.constructor.texto(" ")
            elif hijo.qname == (TEXTNS, "note"):
                self.constructor.avisar(AVISO_NOTAS)
            elif hijo.qname == _MARCO:
                self._marco(hijo, cuadros)
            else:
                self._contenido(hijo, cuadros)

    def _marco(self, marco: Element, cuadros: list[Element]) -> None:
        # Puede haber varias versiones de la misma imagen: vale la primera.
        hijos = {hijo.qname: hijo for hijo in reversed(_elementos(marco))}
        if _CUADRO in hijos:
            cuadros.append(hijos[_CUADRO])
        elif _IMAGEN in hijos:
            alternativo = _texto(hijos.get((SVGNS, "desc"))) or _texto(hijos.get((SVGNS, "title")))
            destino = hijos[_IMAGEN].attributes.get((XLINKNS, "href")) or ""
            try:
                datos = self._paquete.read(destino.removeprefix("./"))
            except KeyError:
                self.constructor.imagen_omitida(M_("no está dentro del documento"), alternativo)
            else:
                self.constructor.imagen(datos, alternativo)

    def _nivel_titulo(self, parrafo: Element) -> int:
        if parrafo.qname == _TITULO:
            return int(parrafo.attributes.get((TEXTNS, "outline-level")) or 1)
        estilo = parrafo.attributes.get((TEXTNS, "style-name"))
        # Los cambios hechos a mano crean un estilo automático que hereda del original.
        if estilo not in _ESTILOS_TITULO:
            estilo = self._estilos.get(estilo)
        return _ESTILOS_TITULO.get(estilo, 0)


def _elementos(nodo: Element) -> list[Element]:
    return [hijo for hijo in nodo.childNodes if hijo.nodeType == Node.ELEMENT_NODE]


def _texto(nodo: Element | None) -> str:
    """Todo el texto del nodo; vacío si no hay nodo."""
    if nodo is None:
        return ""
    return "".join(
        _texto(hijo) if hijo.nodeType == Node.ELEMENT_NODE else hijo.data
        for hijo in nodo.childNodes
    )


def _estilos_superiores(odt) -> dict[str, str | None]:
    """Estilo del que hereda cada estilo automático del texto."""
    return {
        estilo.attributes.get((STYLENS, "name")):
            estilo.attributes.get((STYLENS, "parent-style-name"))
        for estilo in _elementos(odt.automaticstyles)
    }
