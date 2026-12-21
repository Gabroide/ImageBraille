"""Número de página en la primera línea de las páginas de texto, arriba a la derecha."""

from collections.abc import Sequence
from itertools import groupby

from imabraille.i18n import M_
from imabraille.nucleo.braille.maquetacion import ANCHO_MINIMO, maquetar
from imabraille.nucleo.documento_braille import (
    LineaBraille,
    PaginaBraille,
    PaginaGrafica,
    PaginaTexto,
)

# Signo de número (puntos 3, 4, 5 y 6) y cifras del 0 al 9, iguales en las tres tablas.
SIGNO_NUMERO = 0x3C
_CIFRAS = (0x1A, 0x01, 0x03, 0x09, 0x19, 0x11, 0x0B, 0x1B, 0x13, 0x0A)
CELDAS_LIBRES = 3


def celdas_numero(numero: int) -> LineaBraille:
    """Signo de número y cifras."""
    return (SIGNO_NUMERO, *(_CIFRAS[int(cifra)] for cifra in str(numero)))


def reserva(numero: int) -> int:
    """Celdas de la primera línea que no puede usar el texto: las libres y las del número."""
    return CELDAS_LIBRES + len(celdas_numero(numero))


# Con menos caracteres por línea no queda sitio para el texto junto a un número de 4 cifras.
ANCHO_MINIMO_NUMERADA = ANCHO_MINIMO + reserva(9999)


def numerar(paginas: Sequence[PaginaBraille], ancho: int, alto: int) -> list[PaginaBraille]:
    """Páginas con su número; puede haber más que antes, porque el texto tiene menos sitio.

    Las gráficas cuentan, pero no llevan número. El texto maquetado se vuelve a repartir. En el
    braille abierto de un archivo o escrito a mano las líneas no cambian: si la primera no deja
    sitio, el número va en una línea para él solo y las demás bajan.
    """
    if ancho < ANCHO_MINIMO_NUMERADA:
        raise ValueError(
            M_("Para numerar las páginas hacen falta {minimo} caracteres por línea "
               "y en este papel caben {ancho}.", minimo=ANCHO_MINIMO_NUMERADA, ancho=ancho))
    numeradas: list[PaginaBraille] = []
    # Las páginas que salen de una misma maquetación comparten el mismo objeto `bloques`.
    for _, grupo in groupby(paginas, key=lambda p: (type(p), id(getattr(p, "bloques", None)))):
        tramo, primera = list(grupo), len(numeradas) + 1
        if isinstance(tramo[0], PaginaGrafica):
            numeradas += tramo
            continue
        if tramo[0].bloques:
            hojas = maquetar(
                tramo[0].bloques, ancho, alto, lambda indice: reserva(primera + indice))
        else:
            hojas = _bajar_lineas(tramo, ancho, alto, primera)
        numeradas += [_con_numero(h, ancho, n) for n, h in enumerate(hojas, primera)]
    return numeradas


def _bajar_lineas(
    paginas: Sequence[PaginaTexto], ancho: int, alto: int, primera: int
) -> list[PaginaTexto]:
    """Deja sitio en la primera línea de cada página; lo que no cabe pasa a la siguiente."""
    pendientes = list(paginas)
    hojas: list[PaginaTexto] = []
    lineas: list[LineaBraille] = []  # las que no cupieron en la página anterior
    tinta: list[str] = []
    while pendientes or lineas:
        if pendientes:
            pagina = pendientes.pop(0)
            lineas += pagina.lineas
            tinta += pagina.tinta or [""] * len(pagina.lineas)
        if lineas and len(lineas[0]) > ancho - reserva(primera + len(hojas)):
            lineas, tinta = [(), *lineas], ["", *tinta]
        hojas.append(PaginaTexto.desde_lineas(lineas[:alto], tinta[:alto]))
        lineas, tinta = lineas[alto:], tinta[alto:]
        while lineas and not lineas[0]:
            lineas, tinta = lineas[1:], tinta[1:]
    return hojas


def _con_numero(pagina: PaginaTexto, ancho: int, numero: int) -> PaginaTexto:
    celdas = celdas_numero(numero)
    linea, *resto = pagina.lineas or ((),)
    hueco = (0,) * (ancho - len(celdas) - len(linea))
    return PaginaTexto(((*linea, *hueco, *celdas), *resto), pagina.tinta)
