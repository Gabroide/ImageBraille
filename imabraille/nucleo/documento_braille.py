"""Modelo común de los documentos braille: una lista de páginas de texto o gráficas."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import Enum, auto
from itertools import groupby

from imabraille.i18n import M_
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.legibilidad.origen import MapaOrigen
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.rotulos.modelo import Rotulo

LineaBraille = tuple[int, ...]


class Estilo(Enum):
    """Forma de colocar un bloque de texto."""

    PARRAFO = auto()
    TITULO = auto()
    LISTA = auto()


@dataclass(frozen=True)
class Bloque:
    """Párrafo, título o elemento de lista ya traducido a máscaras, y su texto original.

    `fuente` es el texto con sus fórmulas incrustadas, si las lleva, para traducirlo otra vez.
    """

    mascaras: Sequence[int]
    estilo: Estilo = Estilo.PARRAFO
    texto: str = ""
    fuente: str = ""


@dataclass(frozen=True)
class PaginaTexto:
    """Líneas de máscaras de 6 puntos, sin blancos ni líneas vacías al final.

    `tinta` es el texto original de cada línea, o nada si no se conoce. `bloques` es el texto que
    se maquetó, el mismo objeto en todas sus páginas, para poder repartirlo de nuevo.
    """

    lineas: tuple[LineaBraille, ...]
    tinta: tuple[str, ...] = field(default=(), compare=False)
    bloques: tuple[Bloque, ...] = field(default=(), compare=False, repr=False)

    @classmethod
    def desde_lineas(
        cls, lineas: Iterable[Iterable[int]], tinta: Sequence[str] = ()
    ) -> "PaginaTexto":
        """Crea la página quitando los blancos finales de línea y de página."""
        limpias = [tuple(linea) for linea in lineas]
        for numero, linea in enumerate(limpias):
            while linea and not linea[-1]:
                linea = linea[:-1]
            limpias[numero] = linea
        while limpias and not limpias[-1]:
            limpias.pop()
        return cls(tuple(limpias), tuple(tinta[:len(limpias)]))


@dataclass(frozen=True)
class PaginaGrafica:
    """Página dibujada con los puntos de una malla.

    La imagen original, con los bytes de su archivo, y sus rótulos solo salen en la copia en tinta.
    Sin `encaje`, la imagen ocupa toda la malla. `origen` es el de los puntos antes de editarlos,
    para la revisión de legibilidad.
    """

    malla: MallaPuntos
    imagen: bytes = field(default=b"", compare=False, repr=False)
    rotulos: tuple[Rotulo, ...] = field(default=(), compare=False)
    encaje: Encaje | None = field(default=None, compare=False)
    origen: MapaOrigen = field(default=MapaOrigen(), compare=False, repr=False)


PaginaBraille = PaginaTexto | PaginaGrafica


class DocumentoNoValido(ValueError):
    """El documento no cabe en la página elegida o está vacío."""


def tramos(paginas: Sequence[PaginaBraille]) -> list[list[PaginaBraille]]:
    """Grupos de páginas seguidas del mismo tipo, en orden."""
    return [list(grupo) for _, grupo in groupby(paginas, key=type)]


def comprobar_documento(paginas: Sequence[PaginaBraille], pagina: Pagina) -> None:
    """Lanza DocumentoNoValido si alguna página no corresponde al papel."""
    if not paginas:
        raise DocumentoNoValido(M_("El documento no tiene páginas."))
    ancho, alto = pagina.caracteres_por_linea, pagina.lineas_por_pagina
    for numero, hoja in enumerate(paginas, 1):
        if isinstance(hoja, PaginaGrafica):
            if hoja.malla.pagina != pagina:
                raise DocumentoNoValido(M_(
                    "Página {numero}: la malla no corresponde a la página indicada.",
                    numero=numero))
        elif len(hoja.lineas) > alto:
            raise DocumentoNoValido(M_(
                "Página {numero}: tiene {lineas} líneas y caben {alto}.",
                numero=numero, lineas=len(hoja.lineas), alto=alto))
        elif any(len(linea) > ancho for linea in hoja.lineas):
            raise DocumentoNoValido(M_(
                "Página {numero}: hay líneas de más de {ancho} caracteres, que no caben.",
                numero=numero, ancho=ancho))
