"""Símbolos que lleva cada elemento de una figura."""

from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, Simbolo

from .elementos import (
    Circular, Conica, Elemento, Elipse, Lineal, Poligono, Punto, TipoConica,
)


def simbolos_de(
    elementos: tuple[Elemento, ...], juego: JuegoSimbolos
) -> list[tuple[Simbolo, Punto]]:
    """Puntos y vértices, incluidos; centros, notables."""
    pedidos: list[tuple[Simbolo, Punto]] = []
    for e in elementos:
        if isinstance(e, Punto):
            pedidos.append((juego.incluido, e))
        elif isinstance(e, Lineal) and e.marcar_puntos:
            pedidos += [(juego.incluido, p) for p in (e.inicio, e.fin)]
        elif isinstance(e, Poligono):
            pedidos += [(juego.incluido, v) for v in e.vertices if e.marcar_vertices]
            pedidos += [(juego.notable, e.centro)] if e.marcar_centro else []
        elif isinstance(e, Circular | Elipse) and (e.marcar_centro or e.centro.nombre):
            pedidos.append((juego.notable, e.centro))
        elif isinstance(e, Conica) and e.centro.nombre:
            es_vertice = e.tipo is TipoConica.PARABOLA
            pedidos.append((juego.incluido if es_vertice else juego.notable, e.centro))
    return pedidos
