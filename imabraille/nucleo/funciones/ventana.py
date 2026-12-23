"""Ventana de la gráfica (rango de x e y y paso de las marcas) y su escala en el papel."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

from .cortes import hallar_cortes
from .estudio import evaluar
from .modelo import Funcion, Grafica
from .puntos import puntos_notables
from .resultados import Estudio

MARGEN = 4  # puntos alrededor de la curva, para símbolos, marcas largas y flechas
MINIMO = 5.0  # la ventana automática llega al menos de -5 a 5
HOLGURA = 0.15
MAX_MARCAS = 20
PUNTOS_ENTRE_MARCAS = 3
MIN_PUNTOS = 20  # en cada sentido, para que quepa una gráfica
MIN_PUNTOS_PERIODO = 8
MAX_ABSCISAS = 20  # si hay infinitos puntos sin periodo, los más cercanos al 0
DESCARTE = 0.02
_MUESTRAS = 2001


class ErrorVentana(ValueError):
    """Ventana no válida o que no se puede dibujar en la página."""


@dataclass(frozen=True)
class Ventana:
    """Parte del plano que se dibuja y distancia entre marcas de cada eje."""

    x_min: float
    x_max: float
    y_min: float
    y_max: float
    paso_x: float
    paso_y: float

    def __post_init__(self) -> None:
        _comprobar_rango("x", self.x_min, self.x_max)
        _comprobar_rango("y", self.y_min, self.y_max)
        for eje, paso in (("x", self.paso_x), ("y", self.paso_y)):
            if not (math.isfinite(paso) and paso > 0):
                raise ErrorVentana(
                    M_("El paso de las marcas del eje {eje} debe ser mayor que 0", eje=eje))


@dataclass(frozen=True)
class Escala:
    """Paso de las coordenadas de la gráfica a mm de la malla."""

    ventana: Ventana
    pagina: Pagina

    @property
    def puntos_x(self) -> int:
        """Distancias entre puntos que ocupa la ventana a lo ancho; es par, para centrar."""
        return _utiles(self.pagina.columnas)

    @property
    def puntos_y(self) -> int:
        """Distancias entre puntos que ocupa la ventana a lo alto."""
        return _utiles(self.pagina.filas)

    @property
    def mm_por_unidad_x(self) -> float:
        """Milímetros de papel de una unidad del eje x."""
        v = self.ventana
        return self.puntos_x * self.pagina.distancia_mm / (v.x_max - v.x_min)

    @property
    def mm_por_unidad_y(self) -> float:
        """Milímetros de papel de una unidad del eje y."""
        v = self.ventana
        return self.puntos_y * self.pagina.distancia_mm / (v.y_max - v.y_min)

    @property
    def x_del_eje_y(self) -> float:
        """Abscisa donde se dibuja el eje y: 0 o, si no cabe, el borde más cercano."""
        return min(max(0.0, self.ventana.x_min), self.ventana.x_max)

    @property
    def y_del_eje_x(self) -> float:
        """Ordenada donde se dibuja el eje x: 0 o, si no cabe, el borde más cercano."""
        return min(max(0.0, self.ventana.y_min), self.ventana.y_max)

    def a_mm(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Puntos (x, y) en mm de la malla, uno por fila."""
        # La columna y la fila que sobran quedan junto a las flechas.
        arriba = self.pagina.filas - 1 - MARGEN - self.puntos_y
        return np.column_stack([
            MARGEN * self.pagina.distancia_mm + (x - self.ventana.x_min) * self.mm_por_unidad_x,
            arriba * self.pagina.distancia_mm + (self.ventana.y_max - y) * self.mm_por_unidad_y,
        ])

    def a_punto(self, x: float, y: float, malla: MallaPuntos) -> tuple[int, int]:
        """Fila y columna del punto (x, y), que debe estar en la ventana."""
        punto = malla.mm_a_punto(*self.a_mm(np.array([x]), np.array([y]))[0])
        if punto is None:
            raise ValueError(M_("Punto fuera de la ventana: ({x}, {y})", x=x, y=y))
        return punto


def marcas(inferior: float, superior: float, paso: float) -> range:
    """Múltiplos del paso que hay en el intervalo: k tal que la marca está en k·paso."""
    margen = 1e-9
    return range(math.ceil(inferior / paso - margen), math.floor(superior / paso + margen) + 1)


def elegir_paso(
    inferior: float, superior: float, puntos: int, max_marcas: int = MAX_MARCAS
) -> float:
    """Menor paso 1, 2 o 5 × 10ⁿ con las marcas separadas y sin pasar del máximo."""
    ancho = superior - inferior
    exponente = math.floor(math.log10(ancho / max_marcas)) - 1
    while True:
        for cifra in (1, 2, 5):
            paso = float(f"{cifra}e{exponente}")
            if _caben(inferior, superior, paso, puntos, max_marcas):
                return paso
        exponente += 1


def hasta_marca(
    inferior: float, superior: float, puntos: int, max_marcas: int = MAX_MARCAS
) -> tuple[float, float, float]:
    """Amplía el rango hasta la marca siguiente de cada lado. Devuelve también el paso."""
    paso = 0.0
    while True:
        siguiente = elegir_paso(inferior, superior, puntos, max_marcas)
        if siguiente <= paso:
            return inferior, superior, paso
        paso = siguiente
        inferior = math.floor(inferior / paso + 1e-9) * paso
        superior = math.ceil(superior / paso - 1e-9) * paso


def crear_ventana(
    x_min: float, x_max: float, y_min: float, y_max: float, pagina: Pagina,
    paso_x: float | None = None, paso_y: float | None = None,
) -> Ventana:
    """Ventana elegida por el usuario. Los pasos que no se dan se calculan."""
    _comprobar_rango("x", x_min, x_max)
    _comprobar_rango("y", y_min, y_max)
    if paso_x is None:
        paso_x = elegir_paso(x_min, x_max, _utiles(pagina.columnas))
    if paso_y is None:
        paso_y = elegir_paso(y_min, y_max, _utiles(pagina.filas))
    return Ventana(x_min, x_max, y_min, y_max, paso_x, paso_y)


def ventana_automatica(grafica: Grafica, estudios: Sequence[Estudio], pagina: Pagina) -> Ventana:
    """Ventana que muestra lo más importante de todas las funciones y sus cortes.

    Los bordes quedan en una marca.
    """
    rango_x = _unir([_rango_x(e) for e in estudios])
    cortes = _cortes(grafica, estudios, *rango_x) if grafica.varias else []
    if cortes:
        rango_x = _con_holgura([x for x, _ in cortes], *rango_x)
    x_min, x_max, paso_x = hasta_marca(*rango_x, _utiles(pagina.columnas))
    rangos_y = [
        _rango_y(c.funcion, e, x_min, x_max) for c, e in zip(grafica.curvas, estudios)
    ]
    rango_y = _unir([*rangos_y, *((y, y) for _, y in cortes)])
    y_min, y_max, paso_y = hasta_marca(*rango_y, _utiles(pagina.filas))
    return Ventana(x_min, x_max, y_min, y_max, paso_x, paso_y)


def con_misma_escala(ventana: Ventana, pagina: Pagina) -> Ventana:
    """Amplía el rango de un eje, sin mover su centro, para que las unidades midan igual."""
    ancho, alto = _utiles(pagina.columnas), _utiles(pagina.filas)
    v = ventana
    unidad = max((v.x_max - v.x_min) / ancho, (v.y_max - v.y_min) / alto)
    x, y = (v.x_min + v.x_max) / 2, (v.y_min + v.y_max) / 2
    dx, dy = unidad * ancho / 2, unidad * alto / 2
    paso = max(
        v.paso_x, v.paso_y, elegir_paso(x - dx, x + dx, ancho), elegir_paso(y - dy, y + dy, alto)
    )
    return Ventana(x - dx, x + dx, y - dy, y + dy, paso, paso)


def comprobar_ventana(ventana: Ventana, estudio: Estudio | None, pagina: Pagina) -> None:
    """Lanza `ErrorVentana` si la gráfica, o los ejes solos, no caben o no se podrían leer."""
    v = ventana
    ancho, alto = _utiles(pagina.columnas), _utiles(pagina.filas)
    if min(ancho, alto) < MIN_PUNTOS:
        raise ErrorVentana(M_("La página es demasiado pequeña para una gráfica"))
    for eje, inferior, superior, paso, puntos in (
        ("x", v.x_min, v.x_max, v.paso_x, ancho), ("y", v.y_min, v.y_max, v.paso_y, alto),
    ):
        if not _caben(inferior, superior, paso, puntos):
            propuesto = f"{elegir_paso(inferior, superior, puntos):g}".replace(".", ",")
            raise ErrorVentana(M_(
                "Las marcas del eje {eje} quedan demasiado juntas o son más de {maximo}. "
                "Use un paso mayor, por ejemplo {propuesto}",
                eje=eje, maximo=MAX_MARCAS, propuesto=propuesto))
    for r in estudio.repeticiones if estudio else ():
        periodos = (v.x_max - v.x_min) / r.periodo.aproximado
        if periodos * MIN_PUNTOS_PERIODO > ancho:
            raise ErrorVentana(M_(
                "En el rango de x hay unos {periodos:.0f} periodos y no se distinguirían. Caben "
                "{caben}: use un rango menor", periodos=periodos, caben=ancho // MIN_PUNTOS_PERIODO))


def _utiles(puntos: int) -> int:
    return (puntos - 1 - 2 * MARGEN) // 2 * 2


def _caben(
    inferior: float, superior: float, paso: float, puntos: int, max_marcas: int = MAX_MARCAS
) -> bool:
    separadas = paso * puntos / (superior - inferior) >= PUNTOS_ENTRE_MARCAS - 1e-9
    return separadas and len(marcas(inferior, superior, paso)) <= max_marcas


def _comprobar_rango(eje: str, inferior: float, superior: float) -> None:
    if not (math.isfinite(inferior) and math.isfinite(superior)):
        raise ErrorVentana(M_("El rango de {eje} debe tener dos números", eje=eje))
    if inferior >= superior:
        raise ErrorVentana(M_("El valor mínimo de {eje} debe ser menor que el máximo", eje=eje))
    if superior - inferior < 1e-6 * max(abs(inferior), abs(superior), 1e-3):
        raise ErrorVentana(M_("El rango de {eje} es demasiado pequeño", eje=eje))


def _unir(rangos: list[tuple[float, float]]) -> tuple[float, float]:
    return min(menor for menor, _ in rangos), max(mayor for _, mayor in rangos)


def _con_holgura(xs: list[float], izquierda: float, derecha: float) -> tuple[float, float]:
    """El rango, ampliado si hace falta para que los puntos no queden en el borde."""
    menor, mayor = min(xs), max(xs)
    holgura = HOLGURA * (max(mayor, derecha) - min(menor, izquierda))
    return min(izquierda, menor - holgura), max(derecha, mayor + holgura)


def _cortes(
    grafica: Grafica, estudios: Sequence[Estudio], x_min: float, x_max: float
) -> list[tuple[float, float]]:
    """Cortes que debe incluir la ventana; ninguno si no se acaban."""
    desde, hasta, margen = -math.inf, math.inf, 0.0
    if any(e.repeticiones or e.limitado for e in estudios):
        margen = (x_max - x_min) / 2
        desde, hasta = x_min - 2 * margen, x_max + 2 * margen
    puntos = [
        (p.x.aproximado, p.y.aproximado)
        for par in hallar_cortes(grafica, desde, hasta) for p in par.puntos
    ]
    siguen = margen and any(not x_min - margen <= x <= x_max + margen for x, _ in puntos)
    return [] if siguen or len(puntos) > MAX_ABSCISAS else puntos


def _rango_x(estudio: Estudio) -> tuple[float, float]:
    puntos = _abscisas(estudio)
    minimo = MINIMO
    for r in estudio.repeticiones:
        # Al menos 2 periodos; si son cortos, 5, aunque no se llegue al mínimo.
        medio = max(r.periodo.aproximado, min(MINIMO, 2.5 * r.periodo.aproximado))
        if r.hacia_izquierda and r.hacia_derecha:
            return -medio, medio
        minimo = min(minimo, medio)
        if r.hacia_derecha:
            puntos.append(r.base.inferior.aproximado + 2 * medio)
        else:
            puntos.append(r.base.superior.aproximado - 2 * medio)
    return _con_holgura(puntos or [0.0], -minimo, minimo)


def _abscisas(estudio: Estudio) -> list[float]:
    """Todas las que debe incluir la ventana."""
    valores = [
        *estudio.raices, *(e.punto.x for e in estudio.extremos),
        *(p.x for p in estudio.inflexiones), *(d.x for d in estudio.discontinuidades),
        *(u.x for u in estudio.uniones), *(d.x for d in estudio.no_derivables),
        *(v.x for v in estudio.verticales),
        *(x for i in estudio.dominio for x in (i.inferior, i.superior)),
    ]
    finitos = sorted({v.aproximado for v in valores if not v.es_infinito}, key=abs)
    return finitos[:MAX_ABSCISAS] if estudio.limitado else finitos


def _rango_y(
    funcion: Funcion, estudio: Estudio, x_min: float, x_max: float
) -> tuple[float, float]:
    ys = evaluar(funcion, np.linspace(x_min, x_max, _MUESTRAS))
    ys = ys[np.isfinite(ys)]
    if estudio.verticales and ys.size:
        lejos = np.abs(ys - np.median(ys))
        ys = ys[lejos <= np.quantile(lejos, 1 - DESCARTE)]
    notables = [p.y.aproximado for p in puntos_notables(funcion, estudio, x_min, x_max)]
    todos = np.concatenate([ys, notables, [-MINIMO, MINIMO]])
    return float(todos.min()), float(todos.max())
