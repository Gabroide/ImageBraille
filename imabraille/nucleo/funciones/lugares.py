"""Abscisas de una función en las que hay algo que anunciar al recorrerla."""

import math
from dataclasses import dataclass
from enum import Enum

import numpy as np

from imabraille.i18n import Contenido

from .descripcion import describir_valor
from .estudio import evaluar
from .modelo import Funcion
from .numeros import Valor, escribir, mismo, valor_exacto
from .puntos import ClasePunto, PuntoNotable, copias, puntos_notables
from .resultados import Discontinuidad, Estudio, Monotonia, TipoDiscontinuidad
from .textos import Escritura, texto
from .ventana import Ventana

# Partes del ancho de la ventana. Hasta la primera, dos abscisas son la misma; la segunda, algo
# mayor, es la distancia a la que se mira qué hay a cada lado de un punto.
TOLERANCIA, AL_LADO = 1e-7, 1e-6
_NOTABLES = {
    ClasePunto.RAIZ: "pt_raiz", ClasePunto.MAXIMO: "pt_maximo", ClasePunto.MINIMO: "pt_minimo",
    ClasePunto.INFLEXION: "pt_inflexion", ClasePunto.CORTE: "pt_corte",
}
_TIPOS = {
    TipoDiscontinuidad.EVITABLE: "evitable", TipoDiscontinuidad.SALTO: "salto",
    TipoDiscontinuidad.INFINITA: "infinita", TipoDiscontinuidad.SIN_LIMITE: "sin_limite",
}


class ClaseEvento(Enum):
    """Qué se ha encontrado al moverse."""

    NOTABLE = "punto notable"
    UNION = "unión de tramos"
    DISCONTINUIDAD = "discontinuidad"
    EXTREMO_DOMINIO = "extremo del dominio"
    FUERA_DEL_DOMINIO = "fuera del dominio"


@dataclass(frozen=True)
class Evento:
    """Algo que está en una abscisa del recorrido."""

    clase: ClaseEvento
    x: float
    texto: str


@dataclass(frozen=True)
class Lugar:
    """Abscisa con uno o más eventos. `y` es None si la función no tiene valor en ella."""

    x: float
    y: float | None
    eventos: tuple[Evento, ...]


def hallar_lugares(
    funcion: Funcion, estudio: Estudio, cortes: list[PuntoNotable], ventana: Ventana,
    idioma: Contenido, escritura: Escritura,
) -> list[Lugar]:
    """Todas las abscisas de la ventana con algún evento, de izquierda a derecha.

    `cortes` son los puntos en que la función corta a las demás de la gráfica.
    """
    return _Busqueda(funcion, estudio, ventana, idioma, escritura).lugares(cortes)


def valor_en_x(funcion: Funcion, x: float) -> float | None:
    """f(x), o None fuera del dominio."""
    y = float(evaluar(funcion, np.array([x]))[0])
    return None if math.isnan(y) else y


def monotonia_en(estudio: Estudio, x: float) -> Monotonia | None:
    """Monotonía en una abscisa, o None si el estudio no la da."""
    x = _en_base(estudio, x)
    return next((
        z.clase for z in estudio.monotonia
        if z.intervalo.inferior.aproximado < x < z.intervalo.superior.aproximado), None)


class _Busqueda:
    def __init__(
        self, funcion: Funcion, estudio: Estudio, ventana: Ventana, idioma: Contenido,
        escritura: Escritura,
    ) -> None:
        self._funcion, self._estudio, self._ventana = funcion, estudio, ventana
        self._idioma, self._escritura = idioma, escritura
        self._ancho = ventana.x_max - ventana.x_min

    def lugares(self, cortes: list[PuntoNotable]) -> list[Lugar]:
        """Reúne en uno solo los eventos de cada abscisa."""
        funcion, estudio = self._funcion, self._estudio
        desde, hasta = self._ventana.x_min, self._ventana.x_max
        notables = [*puntos_notables(funcion, estudio, desde, hasta), *cortes]
        saltos = [
            (x, d) for d in estudio.discontinuidades for x in copias(d.x, estudio, desde, hasta)]
        uniones = _uniones(funcion)
        candidatas = [p.x for p in notables] + [x for x, _ in saltos] + [x for x, _ in uniones]
        candidatas += [
            x for i in estudio.dominio for borde in (i.inferior, i.superior)
            for x in copias(borde, estudio, desde, hasta)]
        lugares: list[Lugar] = []
        for valor in sorted(candidatas, key=lambda v: v.aproximado):
            x = valor.aproximado
            if not desde <= x <= hasta or (lugares and self._misma(lugares[-1].x, x)):
                continue
            lugar = self._crear_lugar(
                x, [p for p in notables if self._misma(p.x.aproximado, x)],
                next((d for v, d in saltos if self._misma(v.aproximado, x)), None),
                next((clave for v, clave in uniones if self._misma(v.aproximado, x)), None))
            if lugar.eventos:
                lugares.append(lugar)
        return lugares

    def _crear_lugar(
        self, x: float, notables: list[PuntoNotable],
        salto: Discontinuidad | None, union: str | None,
    ) -> Lugar:
        del_dibujo = [p.y.aproximado for p in notables if ClasePunto.EXCLUIDO not in p.clases]
        if salto is not None:
            y = None if salto.valor is None else salto.valor.aproximado
        else:
            y = del_dibujo[0] if del_dibujo else valor_en_x(self._funcion, x)
        eventos: list[Evento] = []

        def anotar(clase: ClaseEvento, frase: str) -> None:
            eventos.append(Evento(clase, x, frase[0].upper() + frase[1:]))

        if union is not None:
            anotar(ClaseEvento.UNION, f"{self._t('rec_union')}, {self._t(union)}")
        lado = self._ancho * AL_LADO
        limites = [] if salto is None else self._limites(salto)
        detalle = ": " + "; ".join(limites) if limites else ""
        if None in (valor_en_x(self._funcion, v) for v in (x - lado, x + lado)):
            incluido = self._t("rec_excluido" if y is None else "rec_incluido")
            anotar(
                ClaseEvento.EXTREMO_DOMINIO, f"{self._t('rec_extremo')}, {incluido}{detalle}")
        elif salto is not None and salto.tipo in _TIPOS:
            tipo = self._t("rec_discontinuidad", tipo=self._t(_TIPOS[salto.tipo]))
            anotar(ClaseEvento.DISCONTINUIDAD, tipo + detalle)
        clases = dict.fromkeys(c for p in notables for c in p.clases if c in _NOTABLES)
        for clase in clases:
            anotar(ClaseEvento.NOTABLE, self._t(_NOTABLES[clase]))
        return Lugar(x, y, tuple(eventos))

    def _limites(self, d: Discontinuidad) -> list[str]:
        def escrito(valor: Valor) -> str:
            if self._escritura is Escritura.SIGNOS:
                return escribir(valor)
            return describir_valor(valor, self._idioma)

        return [
            self._t(clave, f=self._funcion.nombre, n=escrito(valor))
            for clave, valor in (
                ("limite_izquierda", d.limite_izquierda), ("limite_derecha", d.limite_derecha))
            if valor is not None
        ]

    def _misma(self, x: float, otra: float) -> bool:
        return abs(x - otra) <= self._ancho * TOLERANCIA

    def _t(self, clave: str, **datos: object) -> str:
        return texto(clave, self._idioma, self._escritura, **datos)


def _uniones(funcion: Funcion) -> list[tuple[Valor, str]]:
    """Puntos comunes de dos tramos seguidos y el texto que dice cuál lo incluye."""
    halladas = []
    for uno, otro in zip(funcion.tramos, funcion.tramos[1:]):
        x = valor_exacto(uno.superior.valor)
        if mismo(x, valor_exacto(otro.inferior.valor)):
            clave = "rec_incluido_izquierda" if uno.superior.incluido else (
                "rec_incluido_derecha" if otro.inferior.incluido else "rec_en_ninguno")
            halladas.append((x, clave))
    return halladas


def _en_base(estudio: Estudio, x: float) -> float:
    """La abscisa equivalente de la parte que detalla el estudio, si la función se repite."""
    for r in estudio.repeticiones:
        inferior, superior = r.base.inferior.aproximado, r.base.superior.aproximado
        if (x < inferior and r.hacia_izquierda) or (x > superior and r.hacia_derecha):
            return inferior + (x - inferior) % r.periodo.aproximado
    return x
