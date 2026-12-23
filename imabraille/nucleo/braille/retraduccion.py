"""Páginas ya maquetadas, con otra tabla braille."""

from collections.abc import Sequence
from itertools import groupby

from imabraille.nucleo.braille.maquetacion import Bloque, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaTexto


def se_puede_retraducir(pagina: PaginaBraille) -> bool:
    """Si es de texto y se conoce lo que se maquetó: no en un BRF ni en lo escrito a mano."""
    return isinstance(pagina, PaginaTexto) and bool(pagina.bloques) and all(
        bloque.texto or not any(bloque.mascaras) for bloque in pagina.bloques)


def retraducir(
    paginas: Sequence[PaginaBraille], tabla: Tabla, ancho: int, alto: int
) -> list[PaginaBraille]:
    """Las páginas con su texto en otra tabla; puede haber más o menos.

    Las gráficas y las de texto sin original conocido quedan igual. El idioma del texto no cambia.
    Lanza `ErrorTraduccion`.
    """
    traductor = Traductor()
    nuevas: list[PaginaBraille] = []
    # Las páginas que salen de una misma maquetación comparten el mismo objeto `bloques`.
    for _, grupo in groupby(paginas, key=lambda p: (type(p), id(getattr(p, "bloques", None)))):
        tramo = list(grupo)
        if se_puede_retraducir(tramo[0]):
            tramo = maquetar([
                Bloque(traductor.a_braille(bloque.texto, tabla), bloque.estilo, bloque.texto)
                for bloque in tramo[0].bloques], ancho, alto)
        nuevas += tramo
    return nuevas


def cambia_paginacion(antes: Sequence[PaginaBraille], ahora: Sequence[PaginaBraille]) -> bool:
    """Si hay otro número de páginas o alguna empieza en otra palabra."""
    return [_palabras(p) for p in antes] != [_palabras(p) for p in ahora]


def _palabras(pagina: PaginaBraille) -> list[str]:
    return " ".join(pagina.tinta).split() if isinstance(pagina, PaginaTexto) else []
