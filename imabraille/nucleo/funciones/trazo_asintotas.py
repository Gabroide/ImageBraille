"""Rectas de las asíntotas que pasan por la ventana de una gráfica."""

import numpy as np

from imabraille.i18n import M_
from .muestreo import recortar
from .numeros import escribir_aproximado
from .puntos import copias
from .resultados import Asintota, Estudio
from .ventana import Escala, Ventana


def rectas(estudio: Estudio, escala: Escala) -> list[tuple[str, np.ndarray]]:
    """Nombre y puntos en mm de cada asíntota que pasa por la ventana."""
    v = escala.ventana
    halladas = []
    for a in estudio.verticales:
        for x in copias(a.x, estudio, v.x_min, v.x_max):
            xs = np.full(2, x.aproximado)
            nombre = M_("asíntota vertical x = {x}", x=escribir_aproximado(x.aproximado))
            halladas.append((nombre, escala.a_mm(xs, np.array([v.y_min, v.y_max]))))
    for a in estudio.asintotas:
        desde, hasta = _lado(a, v)
        if desde >= hasta:
            continue
        xs = np.array([desde, hasta])
        ys = a.pendiente.aproximado * xs + a.ordenada.aproximado
        nombre = M_("asíntota oblicua")
        if a.pendiente.aproximado == 0:
            nombre = M_(
                "asíntota horizontal y = {y}", y=escribir_aproximado(a.ordenada.aproximado))
        for t in recortar(xs, ys, v.y_min, v.y_max):
            halladas.append((nombre, escala.a_mm(t[:, 0], t[:, 1])))
    return halladas


def _lado(a: Asintota, v: Ventana) -> tuple[float, float]:
    """La asíntota de un solo lado se dibuja desde el eje y hacia ese lado."""
    return (
        v.x_min if a.en_menos_infinito else max(v.x_min, 0.0),
        v.x_max if a.en_mas_infinito else min(v.x_max, 0.0),
    )
