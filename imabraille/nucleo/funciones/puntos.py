"""Puntos que se marcan en la gráfica, también los que se repiten en cada periodo."""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum

import numpy as np

from .estudio import evaluar
from .modelo import Funcion
from .numeros import CERO, Valor, mismo, valor_aproximado, valor_exacto
from .restricciones import restricciones
from .resultados import Discontinuidad, Estudio, Repeticion
from .segmentos import valor_en
from .simbolico import Calculo


class ClasePunto(Enum):
    INCLUIDO = "extremo incluido"
    EXCLUIDO = "extremo excluido"
    MAXIMO = "máximo relativo"
    MINIMO = "mínimo relativo"
    RAIZ = "corte con el eje x"
    INFLEXION = "punto de inflexión"
    CORTE = "corte entre funciones"


@dataclass(frozen=True)
class PuntoNotable:
    """Punto de la gráfica y por qué se marca. `dibujado` es False si su símbolo no cabe.

    `claves` son las de sus funciones, si la gráfica tiene varias.
    """

    x: Valor
    y: Valor
    clases: tuple[ClasePunto, ...]
    dibujado: bool = True
    claves: tuple[str, ...] = ()


def copias(x: Valor, estudio: Estudio, desde: float, hasta: float) -> Iterator[Valor]:
    """`x` y sus repeticiones entre `desde` y `hasta`."""
    if x.es_infinito:
        return
    repeticion = next((r for r in estudio.repeticiones if _se_repite(x, r)), None)
    if repeticion is None:
        if desde <= x.aproximado <= hasta:
            yield x
        return
    periodo = repeticion.periodo
    margen = 1e-9
    primera = math.ceil((desde - x.aproximado) / periodo.aproximado - margen)
    ultima = math.floor((hasta - x.aproximado) / periodo.aproximado + margen)
    if not repeticion.hacia_izquierda:
        primera = max(primera, 0)
    if not repeticion.hacia_derecha:
        ultima = min(ultima, 0)
    for k in range(primera, ultima + 1):
        if x.exacto is not None and periodo.exacto is not None:
            yield valor_exacto(x.exacto + k * periodo.exacto)
        else:
            yield valor_aproximado(x.aproximado + k * periodo.aproximado)


def _se_repite(x: Valor, r: Repeticion) -> bool:
    """En media recta, el punto donde empieza la función no se repite."""
    if mismo(x, r.base.inferior):
        return r.hacia_izquierda
    if mismo(x, r.base.superior):
        return r.hacia_derecha
    return r.base.inferior.aproximado < x.aproximado < r.base.superior.aproximado


def cortes(estudio: Estudio, desde: float, hasta: float) -> list[float]:
    """Abscisas donde la curva se interrumpe o puede hacerlo."""
    bases = [d.x for d in estudio.discontinuidades] + [v.x for v in estudio.verticales]
    bases += [x for i in estudio.dominio for x in (i.inferior, i.superior)]
    return sorted({c.aproximado for x in bases for c in copias(x, estudio, desde, hasta)})


def puntos_notables(
    funcion: Funcion, estudio: Estudio, desde: float, hasta: float
) -> list[PuntoNotable]:
    """Extremos de tramo, raíces, extremos relativos e inflexiones, de izquierda a derecha."""
    bases: list[tuple[Valor, Valor, ClasePunto]] = []
    for d in estudio.discontinuidades:
        bases += _de_discontinuidad(d)
    bases += _bordes_incluidos(funcion, estudio)
    bases += [
        (e.punto.x, e.punto.y, ClasePunto.MAXIMO if e.es_maximo else ClasePunto.MINIMO)
        for e in estudio.extremos
    ]
    bases += [(x, CERO, ClasePunto.RAIZ) for x in estudio.raices]
    bases += [(p.x, p.y, ClasePunto.INFLEXION) for p in estudio.inflexiones]
    hallados = [
        PuntoNotable(c, y, (clase,))
        for x, y, clase in bases for c in copias(x, estudio, desde, hasta)
    ]
    hallados.sort(key=lambda p: p.x.aproximado)
    reunidos: list[PuntoNotable] = []
    for p in hallados:
        i = _posicion(p, reunidos)
        if i is None:
            reunidos.append(p)
        elif p.clases[0] not in reunidos[i].clases:
            reunidos[i] = PuntoNotable(reunidos[i].x, reunidos[i].y, reunidos[i].clases + p.clases)
    return reunidos


def _posicion(p: PuntoNotable, reunidos: list[PuntoNotable]) -> int | None:
    """Índice del mismo punto entre los anteriores, que están ordenados por x."""
    for i in range(len(reunidos) - 1, -1, -1):
        if not mismo(reunidos[i].x, p.x):
            return None
        if mismo(reunidos[i].y, p.y):
            return i
    return None


def _de_discontinuidad(d: Discontinuidad) -> list[tuple[Valor, Valor, ClasePunto]]:
    """El valor, incluido, y los límites finitos que no se alcanzan."""
    hallados = [] if d.valor is None else [(d.x, d.valor, ClasePunto.INCLUIDO)]
    for limite in (d.limite_izquierda, d.limite_derecha):
        if limite is None or limite.es_infinito:
            continue
        if d.valor is None or not mismo(limite, d.valor):
            hallados.append((d.x, limite, ClasePunto.EXCLUIDO))
    return hallados


def _bordes_incluidos(
    funcion: Funcion, estudio: Estudio
) -> list[tuple[Valor, Valor, ClasePunto]]:
    """Extremos del dominio donde la función acaba en un punto que le pertenece."""
    hallados = []
    for intervalo in estudio.dominio:
        for x, incluido, fuera in (
            (intervalo.inferior, intervalo.incluye_inferior, -1),
            (intervalo.superior, intervalo.incluye_superior, 1),
        ):
            if not incluido:
                continue
            # El borde de la parte estudiada o de un periodo no es un extremo del dominio.
            cerca = x.aproximado + fuera * 1e-6 * max(1.0, abs(x.aproximado))
            if np.isnan(evaluar(funcion, np.array([cerca]))[0]):
                y = valor_de(funcion, x)
                if y is not None:
                    hallados.append((x, y, ClasePunto.INCLUIDO))
    return hallados


def valor_de(funcion: Funcion, x: Valor) -> Valor | None:
    """f(x), o None fuera del dominio."""
    for t in funcion.tramos:
        inferior, superior = valor_exacto(t.inferior.valor), valor_exacto(t.superior.valor)
        if (
            t.inferior.incluido if mismo(x, inferior)
            else t.superior.incluido if mismo(x, superior)
            else inferior.aproximado < x.aproximado < superior.aproximado
        ):
            return valor_en(t.expresion, restricciones(t.expresion)[0], x, Calculo())
    return None


def nombre_simbolo(punto: PuntoNotable) -> str:
    """Símbolo de `JuegoSimbolos` con el que se marca el punto."""
    if ClasePunto.EXCLUIDO in punto.clases:
        return "excluido"
    return "incluido" if ClasePunto.INCLUIDO in punto.clases else "notable"


def es_extremo(p: PuntoNotable) -> bool:
    """Si está en un extremo de tramo o en un salto."""
    return ClasePunto.INCLUIDO in p.clases or ClasePunto.EXCLUIDO in p.clases


def prioridad(p: PuntoNotable) -> int:
    """Extremos de tramo, cortes entre funciones, los demás y los que solo son de inflexión."""
    if es_extremo(p):
        return 0
    if ClasePunto.CORTE in p.clases:
        return 1
    return 3 if p.clases == (ClasePunto.INFLEXION,) else 2


def mismo_simbolo(p: PuntoNotable, otro: PuntoNotable) -> bool:
    """Si están en el mismo lugar y se marcan igual."""
    return (
        mismo(p.x, otro.x) and mismo(p.y, otro.y) and nombre_simbolo(p) == nombre_simbolo(otro)
    )
