"""Elementos `<math>` de un HTML: se reconstruyen como XML válido, sin nada ajeno a MathML."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence

from imabraille.nucleo.braille.texto_matematico import Formula

_ETIQUETA = re.compile(r"m[a-z]+|none|semantics")
_ATRIBUTO = re.compile(r"[a-z][a-z-]*")
_OMITIDOS = {"annotation", "annotation-xml", "script", "style"}
# Caracteres que XML no admite, ni escapados.
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def nombre_local(etiqueta: str) -> str:
    """La etiqueta sin su prefijo: «mml:math» es «math»."""
    return etiqueta.rpartition(":")[2]


class LectorMathml:
    """Recibe las etiquetas y el texto que hay dentro de un `<math>` y da su fórmula."""

    def __init__(self, atributos: Sequence[tuple[str, str | None]]) -> None:
        self._raiz = ET.Element("math")
        self._abiertos = [self._raiz]
        self._omitidos: list[str] = []
        self._latex = _limpiar(dict(atributos).get("alttext") or "")

    def abrir(self, etiqueta: str, atributos: Sequence[tuple[str, str | None]]) -> None:
        """Etiqueta de apertura. Las que no son de MathML se saltan y su texto se conserva."""
        nombre = nombre_local(etiqueta)
        if self._omitidos or nombre in _OMITIDOS:
            self._omitidos.append(nombre)
        elif _ETIQUETA.fullmatch(nombre):
            self._abiertos.append(ET.SubElement(self._abiertos[-1], nombre, {
                clave: _CONTROL.sub("", valor or "")
                for clave, valor in atributos if _ATRIBUTO.fullmatch(clave)}))

    def cerrar(self, etiqueta: str) -> None:
        """Etiqueta de cierre, que cierra también lo que quedó abierto dentro."""
        nombre = nombre_local(etiqueta)
        abiertos: list = self._omitidos or [e.tag for e in self._abiertos[1:]]
        if nombre not in abiertos:
            return
        sobran = abiertos[::-1].index(nombre) + 1
        del (self._omitidos or self._abiertos)[-sobran:]

    def datos(self, texto: str) -> None:
        """Texto del elemento abierto."""
        if self._omitidos:
            return
        padre, limpio = self._abiertos[-1], _CONTROL.sub("", texto)
        if len(padre):
            padre[-1].tail = (padre[-1].tail or "") + limpio
        else:
            padre.text = (padre.text or "") + limpio

    def formula(self) -> Formula | None:
        """La fórmula, o None si está vacía. En tinta, su LaTeX si lo trae o sus signos seguidos."""
        signos = _limpiar(" ".join(self._raiz.itertext()))
        if not signos:
            return None
        tinta = self._latex or signos
        return Formula(ET.tostring(self._raiz, encoding="unicode"), tinta, tinta)


def _limpiar(texto: str) -> str:
    # Sin los signos invisibles de MathML, como la multiplicación que no se escribe.
    return " ".join(re.sub("[\u2061-\u2064]", "", _CONTROL.sub("", texto)).split())
