"""Estudio completo de una función: cálculo simbólico con respaldo numérico."""

from dataclasses import replace

import numpy as np
from sympy import Integer

from . import apartados as ap
from .modelo import Funcion, Tramo
from .numerico import funcion_numerica
from .numeros import CERO, INFINITO, MENOS_INFINITO, Valor, mismo, valor_exacto
from .operaciones import X
from .restricciones import restricciones
from .resultados import (
    Apartado, Curvatura, Derivabilidad, Estudio, Intervalo, Monotonia, Punto, Signo, Simetria,
    Union,
)
from .segmentos import Nodo, Segmento, TramoEstudiado, estudiar_tramo, valor_en
from .simbolico import Calculo


def estudiar(funcion: Funcion) -> Estudio:
    """Estudio de la función. Lo que sympy no resuelve a tiempo se calcula aproximado."""
    calculo = Calculo()
    tramos = [estudiar_tramo(t, calculo) for t in funcion.tramos]
    segmentos = [s for t in tramos for s in t.segmentos]
    nodos, uniones = _enlazar(funcion, tramos, calculo)
    aproximados = set().union(*(t.aproximados for t in tramos))
    repeticiones = tuple(t.repeticion for t in tramos if t.repeticion)

    derivadas: dict[float, Derivabilidad] = {u.x.aproximado: u.derivabilidad for u in uniones}
    for n in nodos:
        if not n.suave and n.izquierda and n.derecha and ap.es_continua(n):
            derivadas.setdefault(n.x.aproximado, ap.derivabilidad(n, calculo))

    def derivable(n: Nodo) -> bool:
        return n.suave or (n.x.aproximado in derivadas and derivadas[n.x.aproximado].derivable)

    def con_tangente(n: Nodo) -> bool:
        d = derivadas.get(n.x.aproximado)
        return derivable(n) or (
            d is not None and None not in (d.derivada_izquierda, d.derivada_derecha)
            and d.derivada_izquierda == d.derivada_derecha
        )

    dominio = ap.unir(i for t in tramos for i in _dominio(t))
    recorrido = _recorrido(segmentos, nodos)
    entero = not repeticiones and all(s.en_dominio for s in segmentos)
    simetria, demostrada = _simetria(
        funcion, dominio, nodos, segmentos if entero else [], calculo
    )
    if not demostrada:
        aproximados.add(Apartado.SIMETRIA)
    limitado = () if all(s.estudiado for s in segmentos) else ap.unir(
        Intervalo(s.inferior, s.superior, True, True) for s in segmentos if s.estudiado
    )
    completa = len(tramos) == 1 and tramos[0].repeticion
    periodo = completa.periodo if completa and (
        completa.hacia_izquierda and completa.hacia_derecha
    ) else None
    if periodo is None and limitado:
        aproximados.add(Apartado.PERIODO)
    return Estudio(
        dominio=dominio,
        recorrido=recorrido,
        raices=tuple(n.x for n in nodos if _es_raiz(n)),
        corte_y=_corte_y(funcion, calculo),
        signo=ap.zonas(
            segmentos, nodos, lambda s: Signo(s.signo),
            lambda n: ap.es_continua(n) and not mismo(n.valor, CERO),
        ),
        discontinuidades=tuple(d for d in map(ap.discontinuidad, nodos) if d),
        uniones=uniones,
        no_derivables=tuple(
            derivadas[n.x.aproximado] for n in nodos
            if n.x.aproximado in derivadas and ap.es_continua(n) and not derivable(n)
        ),
        monotonia=ap.zonas(segmentos, nodos, lambda s: Monotonia(s.tendencia), ap.es_continua),
        extremos=tuple(e for e in map(ap.extremo_relativo, nodos) if e),
        maximo=ap.extremo_absoluto(recorrido, nodos, segmentos, 1),
        minimo=ap.extremo_absoluto(recorrido, nodos, segmentos, -1),
        curvatura=ap.zonas(segmentos, nodos, lambda s: Curvatura(s.curvatura), derivable),
        inflexiones=tuple(
            Punto(n.x, n.valor) for n in nodos if ap.es_inflexion(n, con_tangente)
        ),
        verticales=tuple(v for v in map(ap.asintota_vertical, nodos) if v),
        asintotas=ap.asintotas_en_infinito(nodos, calculo),
        simetria=simetria,
        periodo=periodo,
        repeticiones=repeticiones,
        limitado=limitado,
        aproximados=frozenset(aproximados),
    )


def _enlazar(
    funcion: Funcion, tramos: list[TramoEstudiado], calculo: Calculo
) -> tuple[list[Nodo], tuple[Union, ...]]:
    """Nodos de toda la función; donde se tocan dos tramos queda uno solo."""
    nodos: list[Nodo] = []
    uniones: list[Union] = []
    for i, tramo in enumerate(tramos):
        siguientes = list(tramo.nodos)
        limite = valor_exacto(funcion.tramos[i].inferior.valor)
        if i and mismo(valor_exacto(funcion.tramos[i - 1].superior.valor), limite):
            izquierdo, derecho = nodos.pop(), siguientes.pop(0)
            valor = izquierdo.valor if izquierdo.valor is not None else derecho.valor
            n = replace(
                izquierdo, valor=valor, derecha=derecho.derecha,
                limite_derecha=derecho.limite_derecha, x_derecha=derecho.x_derecha,
            )
            nodos.append(n)
            uniones.append(Union(
                n.x, valor, n.limite_izquierda, n.limite_derecha, ap.es_continua(n),
                ap.derivabilidad(n, calculo),
            ))
        nodos += siguientes
    return nodos, tuple(uniones)


def _dominio(tramo: TramoEstudiado) -> tuple[Intervalo, ...]:
    """Dominio de un tramo. Si ocupa todo el periodo, se extiende hasta el infinito."""
    zonas = ap.dominio_de(tramo.segmentos, tramo.nodos)
    r = tramo.repeticion
    if r and r.hacia_izquierda and r.hacia_derecha and tramo.nodos[0].valor is not None:
        # El final del periodo es el mismo punto que el principio, y no está en los nodos.
        final = Intervalo(r.base.superior, r.base.superior, True, True)
        zonas = ap.unir([*zonas, final])
        if tramo.nodos[0].izquierda is not None and tramo.nodos[0].derecha is None:
            zonas = zonas[1:]
    if r is None or len(zonas) != 1 or not mismo(zonas[0].superior, r.base.superior) or (
        not mismo(zonas[0].inferior, r.base.inferior)
    ):
        return zonas
    zona = zonas[0]
    if r.hacia_izquierda and r.hacia_derecha:
        return (Intervalo(MENOS_INFINITO, INFINITO),) if zona.incluye_inferior else zonas
    if r.hacia_derecha:
        extendida = Intervalo(zona.inferior, INFINITO, zona.incluye_inferior)
        return (extendida,) if zona.incluye_superior else zonas
    extendida = Intervalo(MENOS_INFINITO, zona.superior, False, zona.incluye_superior)
    return (extendida,) if zona.incluye_inferior else zonas


def _recorrido(segmentos: list[Segmento], nodos: list[Nodo]) -> tuple[Intervalo, ...]:
    """Valores que toma f: los de cada segmento, entre sus límites, y los de los nodos."""
    por_x = {v.aproximado: n for n in nodos for v in (n.x, n.x_izquierda, n.x_derecha)}
    zonas = [
        Intervalo(n.valor, n.valor, True, True) for n in nodos if n.valor is not None
    ]
    for s in segmentos:
        valores = sorted(ap.cotas(s, por_x), key=lambda v: v.aproximado)
        if valores:
            llano = mismo(valores[0], valores[-1])
            zonas.append(Intervalo(valores[0], valores[-1], llano, llano))
    return ap.unir(zonas)


def _es_raiz(n: Nodo) -> bool:
    """Corte con el eje x. No lo son los puntos de un intervalo donde f vale 0."""
    lados = [s for s in (n.izquierda, n.derecha) if s is not None and s.estudiado]
    return n.valor is not None and mismo(n.valor, CERO) and all(s.signo for s in lados)


def _corte_y(funcion: Funcion, calculo: Calculo) -> Valor | None:
    for tramo in funcion.tramos:
        if _contiene(tramo, np.zeros(1))[0]:
            return valor_en(tramo.expresion, restricciones(tramo.expresion)[0], CERO, calculo)
    return None


def _contiene(tramo: Tramo, xs: np.ndarray) -> np.ndarray:
    """Qué puntos están entre los límites del tramo."""
    a, b = float(tramo.inferior.valor), float(tramo.superior.valor)
    desde = xs >= a if tramo.inferior.incluido else xs > a
    return desde & (xs <= b if tramo.superior.incluido else xs < b)


def evaluar(funcion: Funcion, xs: np.ndarray) -> np.ndarray:
    """f en cada punto, o NaN fuera del dominio."""
    ys = np.full(xs.shape, np.nan)
    for tramo in funcion.tramos:
        dentro = _contiene(tramo, xs)
        for c in restricciones(tramo.expresion)[0]:
            dentro &= c.cumple(funcion_numerica(c.expresion)(xs))
        ys[dentro] = funcion_numerica(tramo.expresion)(xs)[dentro]
    return np.where(np.isfinite(ys), ys, np.nan)


def _simetria(
    funcion: Funcion, dominio: tuple[Intervalo, ...], nodos: list[Nodo],
    segmentos: list[Segmento], calculo: Calculo,
) -> tuple[Simetria, bool]:
    """Simetría y si es segura: para descartarla basta un punto; para afirmarla, una prueba.

    `segmentos` está vacío si no cubren todo el dominio.
    """
    if not dominio or (segmentos and not _es_simetrico(dominio)):
        return Simetria.NINGUNA, True
    xs = np.concatenate([
        np.linspace(0.0137, 50, 2000), np.geomspace(1e-4, 1e3, 500),
        [abs(n.x.aproximado) for n in nodos if not n.x.es_infinito],
    ])
    directos, opuestos = evaluar(funcion, xs), evaluar(funcion, -xs)
    for simetria, signo in ((Simetria.PAR, 1), (Simetria.IMPAR, -1)):
        if np.allclose(directos, signo * opuestos, rtol=1e-6, atol=1e-9, equal_nan=True):
            return simetria, _demostrar_simetria(funcion, segmentos, signo, calculo)
    return Simetria.NINGUNA, True


def _es_simetrico(dominio: tuple[Intervalo, ...]) -> bool:
    return all(
        np.isclose(a.inferior.aproximado, -b.superior.aproximado)
        and a.incluye_inferior == b.incluye_superior
        and np.isclose(a.superior.aproximado, -b.inferior.aproximado)
        for a, b in zip(dominio, reversed(dominio))
    )


def _demostrar_simetria(
    funcion: Funcion, segmentos: list[Segmento], signo: int, calculo: Calculo
) -> bool:
    """Comprueba la igualdad entre cada fórmula y las que ocupan su reflejo.

    Con `segmentos` se usan sus fórmulas, sin valores absolutos; si no, las de los tramos.
    """
    piezas = [
        (float(t.inferior.valor), float(t.superior.valor), t.expresion) for t in funcion.tramos
    ]
    if segmentos:
        piezas = [(s.inferior.aproximado, s.superior.aproximado, s.f) for s in segmentos]
    parejas = {
        (f, g) for a, b, f in piezas for c, d, g in piezas if max(a, -d) < min(b, -c)
    }
    return all(calculo.es_cero(f - Integer(signo) * g.subs(X, -X)) for f, g in parejas)
