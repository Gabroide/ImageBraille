"""Marca de oculto en la versión del alumno, que solo se guarda si la lleva algo del proyecto."""

from typing import Any

from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.geometria.estado import EstadoFigura

# Lista del estado y nombre de la marca en cada una de sus partes.
_MARCAS = {"funciones": "oculta", "elementos": "oculto"}


def hay_ocultos(estado: EstadoGrafica | EstadoFigura) -> bool:
    """Si alguna función o algún elemento está oculto."""
    funciones = estado.funciones if isinstance(estado, EstadoGrafica) else ()
    return any(f.oculta for f in funciones) or any(e.oculto for e in estado.elementos)


def quitar_marcas(estado: dict[str, Any]) -> None:
    """Deja el JSON como el de las versiones sin ocultos."""
    for lista, marca in _MARCAS.items():
        for parte in estado.get(lista, ()):
            del parte[marca]


def poner_marcas(estado: dict[str, Any]) -> dict[str, Any]:
    """El JSON de una versión sin ocultos, con todo a la vista."""
    return estado | {
        lista: [
            {**parte, marca: False} if isinstance(parte, dict) else parte for parte in estado[lista]]
        for lista, marca in _MARCAS.items() if isinstance(estado.get(lista), list)}
