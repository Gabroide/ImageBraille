"""Claves de los rótulos (a, b, c…) en orden de lectura."""

from collections.abc import Iterable
from dataclasses import replace

from imabraille.nucleo.rotulos.modelo import Rotulo

LETRAS = "abcdefghijklmnopqrstuvwxyz"


def clave(numero: int) -> str:
    """Clave del rótulo `numero`, desde 0: a…z, aa, ab…"""
    texto = ""
    numero += 1
    while numero:
        numero, resto = divmod(numero - 1, len(LETRAS))
        texto = LETRAS[resto] + texto
    return texto


def en_orden_de_lectura(rotulos: Iterable[Rotulo]) -> list[Rotulo]:
    """De arriba abajo y, en cada renglón, de izquierda a derecha.

    Está en el mismo renglón lo que tiene el centro a la altura del primero que lo forma.
    """
    renglones: list[list[Rotulo]] = []
    for rotulo in sorted(rotulos, key=lambda r: (r.rectangulo.centro[1], r.rectangulo.x)):
        if renglones:
            primero = renglones[-1][0].rectangulo
            if rotulo.rectangulo.centro[1] <= primero.y + primero.alto:
                renglones[-1].append(rotulo)
                continue
        renglones.append([rotulo])
    return [
        rotulo for renglon in renglones
        for rotulo in sorted(renglon, key=lambda r: (r.rectangulo.x, r.identificador))]


def asignar_claves(rotulos: Iterable[Rotulo]) -> tuple[Rotulo, ...]:
    """Rótulos ordenados y con clave nueva; los que se dibujan como líneas no la llevan."""
    ordenados = []
    usadas = 0
    for rotulo in en_orden_de_lectura(rotulos):
        ordenados.append(replace(rotulo, clave="" if rotulo.como_lineas else clave(usadas)))
        usadas += not rotulo.como_lineas
    return tuple(ordenados)
