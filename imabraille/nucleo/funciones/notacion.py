"""Notaciones braille de la fórmula. Por ahora solo hay una: con palabras."""

from collections.abc import Callable, Sequence
from typing import Protocol

from imabraille.i18n import Contenido

from .descripcion import describir_funcion
from .modelo import Funcion


class Notacion(Protocol):
    """Forma de escribir la fórmula en braille.

    Devuelve máscaras, no texto: una notación matemática tiene signos propios que no pasan
    por la tabla de texto. `traducir` pasa un texto a máscaras con la tabla elegida.
    """

    nombre: str

    def formula(
        self, funcion: Funcion, idioma: Contenido, traducir: Callable[[str], Sequence[int]]
    ) -> list[Sequence[int]]:
        """Máscaras de la fórmula, una lista por tramo."""


class NotacionPalabras:
    """La fórmula con palabras: «x al cuadrado menos 4»."""

    nombre = "Con palabras"

    def formula(
        self, funcion: Funcion, idioma: Contenido, traducir: Callable[[str], Sequence[int]]
    ) -> list[Sequence[int]]:
        """Máscaras de la fórmula, una lista por tramo."""
        return [traducir(linea) for linea in describir_funcion(funcion, idioma).split("\n")]


NOTACIONES: tuple[Notacion, ...] = (NotacionPalabras(),)
