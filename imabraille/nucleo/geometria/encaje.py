"""Escala de una figura en la página: ajustada o real."""

import math
from collections.abc import Sequence

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.funciones.ventana import (
    MIN_PUNTOS, ErrorVentana, Escala, Ventana, con_misma_escala, elegir_paso,
)
from imabraille.nucleo.pagina import Pagina

from .elementos import Elemento, Lineal
from .exactos import ErrorGeometria
from .trazado import extension

# Puntos libres a cada lado para las claves y para que las rectas se vean seguir.
HOLGURA, HOLGURA_RECTAS = 3, 8
MM_UN_PUNTO = 10.0  # escala de una figura sin tamaño


def encajar(
    elementos: Sequence[Elemento], ejes: bool, mm_por_unidad: float | None, pagina: Pagina,
    ventana: Ventana | None = None,
) -> Escala:
    """Escala con la figura centrada. Sin `mm_por_unidad`, la mayor que cabe.

    Con `ventana`, la de esa parte del plano, ampliada para que las unidades midan igual.

    Con ejes, el origen también debe caber. Lanza `ErrorGeometria` si la figura no cabe.
    """
    puntos = np.vstack([*(extension(e) for e in elementos), *([[0.0, 0.0]] if ejes else [])])
    menor, mayor = puntos.min(axis=0), puntos.max(axis=0)
    # `puntos_x` y `puntos_y` no dependen de la ventana, pero una escala la necesita.
    hoja = Escala(Ventana(0, 1, 0, 1, 1, 1), pagina)
    cuantos = np.array([hoja.puntos_x, hoja.puntos_y])
    if cuantos.min() < MIN_PUNTOS:
        raise ErrorGeometria(M_("La página es demasiado pequeña para una figura"))
    if ventana is not None:
        return Escala(con_misma_escala(ventana, pagina), pagina)
    paso = pagina.distancia_mm
    if mm_por_unidad is None:
        siguen = any(isinstance(e, Lineal) and e.infinita for e in elementos)
        util = (cuantos - 2 * (HOLGURA_RECTAS if siguen else HOLGURA)) * paso
        con_tamano = mayor > menor
        mm_por_unidad = (
            float((util[con_tamano] / (mayor - menor)[con_tamano]).min())
            if con_tamano.any() else MM_UN_PUNTO)
    else:
        _comprobar_tamano((mayor - menor) * mm_por_unidad, (cuantos - 1) * paso, mm_por_unidad)
    return _centrar(menor, mayor, np.zeros(2) if ejes else menor, mm_por_unidad, cuantos, pagina)


def _comprobar_tamano(mide: np.ndarray, cabe: np.ndarray, mm_por_unidad: float) -> None:
    if (mide <= cabe + 1e-6).all():
        return
    maximo = mm_por_unidad * min(c / m for c, m in zip(cabe, mide) if m > 0)
    cifras = 1 if maximo >= 0.1 else 1 - math.floor(math.log10(maximo))
    propuesto = f"{math.floor(maximo * 10**cifras) / 10**cifras:.{cifras}f}".replace(".", ",")
    raise ErrorGeometria(M_(
        "A esa escala la figura mide {ancho:.0f} por {alto:.0f} mm y en la página caben "
        "{ancho_util:.0f} por {alto_util:.0f} mm. Use como mucho {propuesto} mm por unidad",
        ancho=mide[0], alto=mide[1], ancho_util=cabe[0], alto_util=cabe[1], propuesto=propuesto))


def _centrar(
    menor: np.ndarray, mayor: np.ndarray, ancla: np.ndarray, mm_por_unidad: float,
    cuantos: np.ndarray, pagina: Pagina,
) -> Escala:
    """Ventana con la figura en el centro y el ancla justo en un punto de la malla."""
    unidad = pagina.distancia_mm / mm_por_unidad  # unidades del plano entre dos puntos
    inicio = (menor + mayor - cuantos * unidad) / 2
    inicio = ancla - np.rint((ancla - inicio) / unidad) * unidad
    fin = inicio + cuantos * unidad
    try:
        marcas = max(elegir_paso(a, b, n) for a, b, n in zip(inicio, fin, cuantos))
        ventana = Ventana(
            *(float(v) for v in (inicio[0], fin[0], inicio[1], fin[1])), marcas, marcas)
    except ErrorVentana as error:
        raise ErrorGeometria(
            M_("La figura es demasiado pequeña para lo lejos que está del origen")) from error
    return Escala(ventana, pagina)
