"""Elementos que están ocultos en la versión del alumno."""

from collections.abc import Collection, Sequence
from dataclasses import replace

from imabraille.nucleo.funciones.modelo import Estilo, Ocultos, estilo_libre

from .definicion import DatosElemento, construir_elementos
from .elementos import Elemento


def repartir(
    datos: Sequence[DatosElemento], ocultos: Ocultos, usados: Collection[Estilo] = ()
) -> tuple[tuple[Elemento, ...], tuple[Elemento, ...]]:
    """Los elementos que se dibujan y los que no. Lanza `ErrorDatos`.

    Los ocultos destacados van al final, para que las claves de los demás sean las mismas que sin
    ellos, y con un estilo distinto del de los demás y de los `usados`.
    """
    elementos = construir_elementos(datos)
    if ocultos is Ocultos.IGUAL:
        return elementos, ()
    visibles = tuple(e for e, d in zip(elementos, datos) if not d.oculto)
    tapados = tuple(e for e, d in zip(elementos, datos) if d.oculto)
    if ocultos is Ocultos.SIN_DIBUJAR:
        return visibles, tapados
    ocupados = {*usados, *_estilos(visibles)}
    return (*visibles, *(
        replace(e, estilo=estilo_libre(e.estilo, ocupados)) if hasattr(e, "estilo") else e
        for e in tapados)), ()


def estilos_visibles(datos: Sequence[DatosElemento]) -> set[Estilo]:
    """Los de las líneas que no están ocultas."""
    return _estilos(repartir(datos, Ocultos.SIN_DIBUJAR)[0])


def _estilos(elementos: Sequence[Elemento]) -> set[Estilo]:
    return {e.estilo for e in elementos if hasattr(e, "estilo")}
