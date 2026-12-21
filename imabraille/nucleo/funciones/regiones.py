"""Regiones de una gráfica: bajo una curva, entre dos funciones o solución de una inecuación."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from functools import partial

import numpy as np

from imabraille.i18n import M_, Contenido, unir
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region, Trama

from .cortes import CortesPar
from .descripcion import describir_valor
from .estudio import evaluar
from .modelo import ErrorFuncion, Grafica
from .muestreo import MUESTRAS_POR_COLUMNA
from .numeros import Valor
from .puntos import cortes
from .resultados import Estudio
from .textos import texto
from .ventana import Escala


class TipoRegion(Enum):
    BAJO = "reg_bajo"  # entre la curva y el eje x
    ENTRE = "reg_entre"
    ENCIMA = "reg_encima"  # y > f(x)
    DEBAJO = "reg_debajo"  # y < f(x)


@dataclass(frozen=True)
class RegionFuncion:
    """Región que elige el usuario. `clave` y `otra` son las de sus funciones.

    Una inecuación puede no tener límites: ocupa entonces toda la ventana.
    """

    tipo: TipoRegion
    clave: str
    trama: Trama
    otra: str = ""
    desde: Valor | None = None
    hasta: Valor | None = None
    nombre: str = ""

    def __post_init__(self) -> None:
        if (self.tipo is TipoRegion.ENTRE) != bool(self.otra) or self.otra == self.clave:
            raise ErrorFuncion(M_(
                "Solo la región entre dos funciones lleva dos, y deben ser distintas"))
        if (self.desde is None) != (self.hasta is None):
            raise ErrorFuncion(M_("Una región debe tener los dos límites o ninguno"))
        if self.desde is None or self.hasta is None:
            if self.tipo in (TipoRegion.BAJO, TipoRegion.ENTRE):
                raise ErrorFuncion(M_("La región necesita un límite inferior y otro superior de x"))
        elif self.desde.es_infinito or self.hasta.es_infinito:
            raise ErrorFuncion(M_("Los límites de una región deben ser números"))
        elif self.desde.aproximado >= self.hasta.aproximado:
            raise ErrorFuncion(M_("El límite inferior de la región debe ser menor que el superior"))


def region_entre_cortes(
    cortes_par: CortesPar, numero: int, trama: Trama, nombre: str = ""
) -> RegionFuncion:
    """Región entre dos funciones desde su corte `numero`, contado desde 0, hasta el siguiente."""
    if not 0 <= numero < len(cortes_par.puntos) - 1:
        raise ErrorFuncion(M_("No hay dos puntos de corte seguidos en ese lugar"))
    uno, otro = cortes_par.puntos[numero:numero + 2]
    return RegionFuncion(
        TipoRegion.ENTRE, cortes_par.claves[0], trama, cortes_par.claves[1], uno.x, otro.x, nombre)


def describir_region(region: RegionFuncion, idioma: Contenido) -> str:
    """Por ejemplo, «entre las curvas a y b, de x igual a 0 a x igual a 2»."""
    frase = texto(region.tipo.value, idioma, funcion=region.clave, otra=region.otra)
    if region.desde is None or region.hasta is None:
        return frase
    return texto(
        "reg_limites", idioma, region=frase, desde=describir_valor(region.desde, idioma),
        hasta=describir_valor(region.hasta, idioma))


def crear_regiones(
    region: RegionFuncion, grafica: Grafica, estudios: Sequence[Estudio], escala: Escala
) -> list[Region]:
    """Partes de la región dentro de la ventana, en mm; ninguna si no se ve."""
    v = escala.ventana
    elegidas = [
        (c.funcion, e) for clave in (region.clave, region.otra) if clave
        for c, e in zip(grafica.curvas, estudios) if c.clave == clave
    ]
    if len(elegidas) != 1 + bool(region.otra):
        raise ErrorFuncion(M_("La región usa una función que no está en la gráfica"))
    a = v.x_min if region.desde is None else max(region.desde.aproximado, v.x_min)
    b = v.x_max if region.hasta is None else min(region.hasta.aproximado, v.x_max)
    if a >= b:
        return []
    xs = np.linspace(a, b, int((b - a) * escala.mm_por_unidad_x / escala.pagina.distancia_mm
                               * MUESTRAS_POR_COLUMNA) + 2)
    # A cada lado de una discontinuidad, muy cerca, para que el salto salga vertical.
    saltos = np.array([c for _, e in elegidas for c in cortes(e, a, b)])
    hueco = 1e-9 * max(1.0, abs(a), abs(b))
    xs = np.unique(np.clip(np.concatenate([xs, saltos - hueco, saltos + hueco]), a, b))
    f, *resto = (evaluar(funcion, xs) for funcion, _ in elegidas)
    match region.tipo:
        case TipoRegion.ENCIMA:
            abajo, arriba = f, np.full(xs.shape, v.y_max)
        case TipoRegion.DEBAJO:
            abajo, arriba = np.full(xs.shape, v.y_min), f
        case _:
            otra = resto[0] if resto else np.zeros(xs.shape)
            abajo, arriba = np.minimum(f, otra), np.maximum(f, otra)
    abajo, arriba = np.clip(abajo, v.y_min, v.y_max), np.clip(arriba, v.y_min, v.y_max)
    nombre = region.nombre or unir((partial(describir_region, region),))
    return [
        Region(
            f"{region.tipo.name}-{region.clave}{region.otra}-{n}",
            tuple(map(tuple, np.concatenate([
                escala.a_mm(xs[i:j], arriba[i:j]), escala.a_mm(xs[i:j], abajo[i:j])[::-1]
            ]).tolist())),
            nombre=nombre, trama=region.trama, origen=OrigenRegion.GRAFICA)
        for n, (i, j) in enumerate(_partes(arriba - abajo, (v.y_max - v.y_min) * 1e-9))
    ]


def _partes(alturas: np.ndarray, minimo: float) -> list[tuple[int, int]]:
    """Índices [i, j) de cada parte con altura, con la muestra que la cierra a cada lado."""
    con_altura = np.concatenate([[False], alturas > minimo, [False]])
    cambios = np.flatnonzero(con_altura[:-1] != con_altura[1:])
    partes = []
    for i, j in zip(cambios[::2].tolist(), cambios[1::2].tolist()):
        i -= i > 0 and not np.isnan(alturas[i - 1])
        j += j < alturas.size and not np.isnan(alturas[j])
        if j - i > 1:
            partes.append((i, j))
    return partes
