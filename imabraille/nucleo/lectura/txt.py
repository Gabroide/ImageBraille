"""Lector de texto sin formato."""

import re
from pathlib import Path

from imabraille.nucleo.braille.tratamiento import decodificar_texto
from imabraille.nucleo.lectura.constructor import Constructor, texto_de_lista
from imabraille.nucleo.lectura.modelo import Documento


def leer(ruta: Path) -> Documento:
    """Párrafos separados por líneas en blanco; las líneas con viñeta o número son listas."""
    constructor = Constructor()
    for parrafo in re.split(r"\n\s*\n", decodificar_texto(ruta.read_bytes())):
        lista = 0
        for linea in parrafo.split("\n"):
            elemento = texto_de_lista(linea)
            if elemento is not None:
                constructor.cerrar(lista=lista)
                lista = 1
            constructor.texto((linea if elemento is None else elemento) + " ")
        constructor.cerrar(lista=lista)
    return constructor.documento("", ruta)
