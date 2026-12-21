"""Reparto de las páginas en hojas: a una cara o a doble cara, sin gráficas en los reversos."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import groupby

from imabraille.i18n import M_
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto

# Una hoja tiene una página (reverso en blanco) o dos (anverso y reverso).
Hoja = tuple[PaginaBraille, ...]


@dataclass(frozen=True)
class Reparto:
    """Hojas en orden de impresión. A una cara, cada una lleva una sola página."""

    hojas: tuple[Hoja, ...]
    doble_cara: bool

    @property
    def paginas(self) -> tuple[PaginaBraille, ...]:
        """Páginas con contenido, en orden."""
        return tuple(pagina for hoja in self.hojas for pagina in hoja)

    @property
    def caras(self) -> tuple[PaginaBraille, ...]:
        """Lo que se envía: a doble cara, con una página vacía en cada reverso libre.

        El reverso de la última hoja no se envía: detrás no hay nada.
        """
        if not self.doble_cara or not self.hojas:
            return self.paginas
        vacia = PaginaTexto(())
        return tuple(
            cara for hoja in self.hojas[:-1] for cara in (*hoja, vacia)[:2]) + self.hojas[-1]

    @property
    def vacias(self) -> int:
        """Páginas en blanco añadidas."""
        return len(self.caras) - len(self.paginas)

    def resumen(self) -> str:
        """«Hojas: 4. Caras impresas: 6. Páginas en blanco añadidas: 2.»"""
        return M_(
            "Hojas: {hojas}. Caras impresas: {caras}. Páginas en blanco añadidas: {vacias}.",
            hojas=len(self.hojas), caras=len(self.paginas), vacias=self.vacias)

    def trabajos(self) -> "list[Reparto]":
        """Un reparto por cada tramo seguido de texto o de gráficas.

        Cada trabajo empieza en una hoja nueva; solo va a doble cara si alguna hoja tiene reverso.
        """
        grupos = groupby(self.hojas, key=lambda hoja: isinstance(hoja[0], PaginaGrafica))
        tramos = [tuple(grupo) for _, grupo in grupos]
        return [Reparto(tramo, any(len(hoja) == 2 for hoja in tramo)) for tramo in tramos]


def hay_texto(documentos: Iterable[Sequence[PaginaBraille]]) -> bool:
    """Si alguna página es de texto: solo entonces se puede numerar o usar las dos caras."""
    return any(isinstance(pagina, PaginaTexto) for paginas in documentos for pagina in paginas)


def repartir(documentos: Sequence[Sequence[PaginaBraille]], doble_cara: bool) -> Reparto:
    """Reparte las páginas; cada documento empieza en una hoja nueva.

    A doble cara, las gráficas van solas en su hoja y el texto que las sigue empieza en un anverso.
    """
    doble_cara = doble_cara and hay_texto(documentos)
    hojas: list[Hoja] = []
    for paginas in documentos:
        libre = False  # si la última hoja admite texto en el reverso
        for pagina in paginas:
            es_texto = isinstance(pagina, PaginaTexto)
            if es_texto and libre:
                hojas[-1] = (*hojas[-1], pagina)
                libre = False
            else:
                hojas.append((pagina,))
                libre = doble_cara and es_texto
    return Reparto(tuple(hojas), doble_cara)
