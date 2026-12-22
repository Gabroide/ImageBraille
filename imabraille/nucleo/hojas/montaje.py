"""De un gráfico en una `PaginaGrande` a las páginas que se imprimen."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

import numpy as np

from imabraille.i18n import Mensaje
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.imagen import Encaje, decodificar_imagen, encajar
from imabraille.nucleo.legibilidad.origen import Clase, Elemento, MapaOrigen, Punto
from imabraille.nucleo.malla import MallaPuntos

from .ajustes import OpcionesMontaje
from .division import Division, Hoja, PaginaGrande, dividir, zonas_indivisibles
from .guia import hoja_guia
from .instrucciones import paginas_de_montaje
from .marcas import colocar_marcas


@dataclass(frozen=True)
class Montaje:
    """Instrucciones, guía y hojas, en ese orden, y lo que conviene saber antes de imprimirlas."""

    paginas: tuple[PaginaBraille, ...]
    division: Division
    avisos: tuple[Mensaje, ...] = ()


def montar(
    grafica: PaginaGrafica, opciones: OpcionesMontaje = OpcionesMontaje(),
    tabla: Tabla = Tabla.ESPANOL, titulo: str = "",
) -> Montaje:
    """Reparte el gráfico ya editado, cuya malla es la de una `PaginaGrande`.

    Si cabe en una hoja, no se añade nada. Lanza `ErrorHojas` si hacen falta demasiadas hojas y
    `ErrorTraduccion` si no se pueden escribir los números o las instrucciones.
    """
    pagina: PaginaGrande = grafica.malla.pagina
    division = dividir(pagina, zonas_indivisibles(grafica))
    if grafica.imagen and grafica.encaje is None:
        alto, ancho = decodificar_imagen(grafica.imagen, titulo).shape[:2]
        grafica = replace(grafica, encaje=encajar(ancho, alto, pagina))
    if len(division.hojas) == 1:
        return Montaje((_recortar(grafica, division.hojas[0], pagina, frozenset()),), division)
    marcas = colocar_marcas(grafica.malla, division, tabla, opciones.marcas, opciones.numeros)
    avisos = [*division.avisos, *marcas.avisos]
    paginas: list[PaginaBraille] = [*paginas_de_montaje(
        pagina, division, marcas, tabla, titulo, opciones.numeros, opciones.guia)]
    if opciones.guia:
        guia, avisos_guia = hoja_guia(grafica, division, pagina.hoja, tabla)
        paginas.append(guia)
        avisos += avisos_guia
    paginas += [
        _recortar(grafica, hoja, pagina, marcas.puntos[hoja.numero]) for hoja in division.hojas]
    return Montaje(tuple(paginas), division, tuple(avisos))


def montar_paginas(
    paginas: Sequence[PaginaBraille], opciones: OpcionesMontaje, tabla: Tabla, titulo: str = "",
) -> tuple[list[PaginaBraille], tuple[Mensaje, ...]]:
    """Las mismas páginas con el gráfico repartido en su lugar, y los avisos. Lanza como `montar`."""
    montadas: list[PaginaBraille] = []
    avisos: tuple[Mensaje, ...] = ()
    for pagina in paginas:
        if isinstance(pagina, PaginaGrafica) and isinstance(pagina.malla.pagina, PaginaGrande):
            montaje = montar(pagina, opciones, tabla, titulo)
            montadas += montaje.paginas
            avisos += montaje.avisos
        else:
            montadas.append(pagina)
    return montadas, avisos


def _recortar(
    grafica: PaginaGrafica, hoja: Hoja, pagina: PaginaGrande, marcas: frozenset[Punto]
) -> PaginaGrafica:
    """La parte del gráfico de una hoja, desde su primer punto, con sus marcas."""
    zona, paso = hoja.zona, pagina.distancia_mm

    def dentro(punto: Punto) -> bool:
        return zona.fila0 <= punto[0] <= zona.fila1 and zona.columna0 <= punto[1] <= zona.columna1

    def mover(puntos: Iterable[Punto]) -> frozenset[Punto]:
        return frozenset((f - zona.fila0, c - zona.columna0) for f, c in puntos if dentro((f, c)))

    propias = mover(marcas)
    dibujo = list(map(tuple, np.argwhere(grafica.malla.matriz).tolist()))
    origen = grafica.origen.vigente(grafica.malla)
    puntos = {
        (f - zona.fila0, c - zona.columna0): suyos for (f, c), suyos in origen.puntos.items()
        if dentro((f, c))}
    puntos |= dict.fromkeys(propias, frozenset({Elemento(Clase.SIMBOLO, "marcas-de-montaje")}))
    bordes_filas, bordes_columnas = (0, pagina.filas - 1), (0, pagina.columnas - 1)
    siguen = mover(
        (f, c) for f, c in dibujo if f not in bordes_filas and c not in bordes_columnas)
    vectorial = grafica.origen.vectorial
    if vectorial is not None:
        vectorial = vectorial.vigente(grafica.malla).recortar(
            (zona.fila0, zona.columna0), (zona.fila1, zona.columna1), paso)
    encaje, rotulos = grafica.encaje, grafica.rotulos
    if encaje is not None:
        rotulos = tuple(
            r for r in rotulos
            if dentro(tuple(round(mm / paso) for mm in encaje.a_mm(*r.rectangulo.centro)[::-1])))
        encaje = Encaje(
            encaje.mm_por_px, encaje.desplazamiento_x_mm - zona.columna0 * paso,
            encaje.desplazamiento_y_mm - zona.fila0 * paso)
    return PaginaGrafica(
        MallaPuntos(pagina.hoja).con_puntos(mover(dibujo) | propias), grafica.imagen, rotulos,
        encaje,
        MapaOrigen(
            puntos, {elemento: mover(camino) for elemento, camino in origen.huecos.items()},
            origen.pendientes if hoja.numero == 1 else (), en_borde=propias | siguen,
            vectorial=vectorial))
