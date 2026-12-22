"""Claves de las curvas y tramas de las regiones sobre una gráfica ya dibujada."""

from collections.abc import Mapping, Sequence
from functools import partial

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.claves_graficas import ClaveGrafica, ClavesDibujadas, dibujar_claves
from imabraille.nucleo.legibilidad.origen import Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.tramas import crear_texturas

from .modelo import Grafica
from .regiones import RegionFuncion, crear_regiones, describir_region
from .resultados import Estudio
from .simbolos import Posicion
from .ventana import Escala


def dibujar_claves_curvas(
    malla: MallaPuntos, ramas: Mapping[str, Sequence[list[Posicion]]]
) -> tuple[tuple[ClaveGrafica, ...], ClavesDibujadas]:
    """Pone cada clave junto al extremo derecho de las ramas de su curva.

    Devuelve las claves de arriba abajo, o ninguna si no se pueden pasar a braille.
    """
    claves = []
    for clave, recorridos in ramas.items():
        puntos = [p for recorrido in recorridos for p in recorrido]
        if puntos:
            claves.append(ClaveGrafica(clave, *max(puntos, key=lambda p: (p[1], -p[0]))))
    claves.sort(key=lambda c: (c.fila, c.columna))
    try:
        return tuple(claves), dibujar_claves(malla, claves)
    except ErrorTraduccion as error:
        aviso = M_("No se han dibujado las claves. {error}", error=error)
        return (), ClavesDibujadas(malla, (aviso,), np.zeros_like(malla.matriz))


def rellenar_regiones(
    elegidas: Sequence[RegionFuncion], grafica: Grafica, estudios: Sequence[Estudio],
    escala: Escala, malla: MallaPuntos, zonas: np.ndarray,
    registro: Registro,
) -> tuple[np.ndarray, list[str]]:
    """Dibuja las tramas lejos de `zonas`. Devuelve sus puntos, como máscara, y los avisos.

    Apunta las tramas en el `registro`.
    """
    partes, avisos = [], []
    for elegida in elegidas:
        nuevas = crear_regiones(elegida, grafica, estudios, escala)
        partes += nuevas
        if not nuevas:
            nombre = elegida.nombre or partial(describir_region, elegida)
            avisos.append(M_("La región «{nombre}» queda fuera de la ventana.", nombre=nombre))
    texturas = crear_texturas(partes, malla, zonas)
    registro.tramas(texturas, malla)
    tramas = np.zeros_like(zonas)
    for punto in texturas.puntos:
        malla.poner(*punto)
        tramas[punto] = True
    return tramas, [*avisos, *dict.fromkeys(texturas.avisos)]  # una vez aunque afecte a varias partes
