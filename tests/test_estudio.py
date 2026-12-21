"""Estudio de funciones. Los resultados esperados están calculados a mano."""

import math
import time

import pytest
from sympy import Expr, Integer, oo, pi, sqrt

from imabraille.nucleo.funciones import limite_tiempo, simbolico
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.modelo import Funcion, Limite, Tramo
from imabraille.nucleo.funciones.numeros import Valor
from imabraille.nucleo.funciones.resultados import (
    Alcance, Apartado, Curvatura, Estudio, Intervalo, Monotonia, Signo, Simetria,
    TipoDiscontinuidad, Zona,
)

TODA = [(-oo, oo, False, False)]


def tramo(
    texto: str, a: Expr = -oo, b: Expr = oo, con_a: bool = False, con_b: bool = False
) -> Tramo:
    a, b = (v if v in (oo, -oo) else Integer(v) for v in (a, b))
    return Tramo(interpretar(texto), Limite(a, con_a), Limite(b, con_b))


def estudio(*tramos: str | Tramo) -> Estudio:
    """Estudio de la función, que debe tardar menos de 10 segundos."""
    funcion = Funcion(tuple(t if isinstance(t, Tramo) else tramo(t) for t in tramos))
    inicio = time.perf_counter()
    resultado = estudiar(funcion)
    assert time.perf_counter() - inicio < 10
    return resultado


def exactos(valores: tuple[Valor, ...]) -> list[Expr | None]:
    return [v.exacto for v in valores]


def intervalos(zonas: tuple[Intervalo, ...]) -> list[tuple[Expr | None, Expr | None, bool, bool]]:
    return [
        (z.inferior.exacto, z.superior.exacto, z.incluye_inferior, z.incluye_superior)
        for z in zonas
    ]


def zonas(lista: tuple[Zona, ...]) -> list[tuple[Expr | None, Expr | None, object]]:
    return [(z.intervalo.inferior.exacto, z.intervalo.superior.exacto, z.clase) for z in lista]


def extremos(e: Estudio) -> list[tuple[Expr | None, Expr | None, bool]]:
    return [(r.punto.x.exacto, r.punto.y.exacto, r.es_maximo) for r in e.extremos]


def test_parabola() -> None:
    e = estudio("x^2 - 4")
    assert intervalos(e.dominio) == TODA
    assert exactos(e.raices) == [-2, 2]
    assert e.corte_y.exacto == -4
    assert extremos(e) == [(0, -4, False)]
    assert (e.minimo.valor.exacto, e.minimo.alcance) == (-4, Alcance.ALCANZADO)
    assert exactos(e.minimo.puntos) == [0]
    assert e.maximo.alcance is Alcance.NO_ACOTADA
    assert intervalos(e.recorrido) == [(-4, oo, True, False)]
    assert zonas(e.signo) == [
        (-oo, -2, Signo.POSITIVO), (-2, 2, Signo.NEGATIVO), (2, oo, Signo.POSITIVO),
    ]
    assert zonas(e.curvatura) == [(-oo, oo, Curvatura.HACIA_ARRIBA)]
    assert e.simetria is Simetria.PAR
    assert not (e.discontinuidades or e.asintotas or e.verticales or e.aproximados)


def test_cubica() -> None:
    e = estudio("x^3 - 3x")
    assert exactos(e.raices) == [-sqrt(3), 0, sqrt(3)]
    assert extremos(e) == [(-1, 2, True), (1, -2, False)]
    assert e.maximo.alcance is e.minimo.alcance is Alcance.NO_ACOTADA
    assert zonas(e.monotonia) == [
        (-oo, -1, Monotonia.CRECIENTE), (-1, 1, Monotonia.DECRECIENTE),
        (1, oo, Monotonia.CRECIENTE),
    ]
    assert [(p.x.exacto, p.y.exacto) for p in e.inflexiones] == [(0, 0)]
    assert e.simetria is Simetria.IMPAR


def test_hiperbola() -> None:
    e = estudio("1/(x - 1)")
    assert e.raices == ()
    (vertical,) = e.verticales
    assert vertical.x.exacto == 1
    assert (vertical.limite_izquierda.exacto, vertical.limite_derecha.exacto) == (-oo, oo)
    assert [(d.x.exacto, d.tipo) for d in e.discontinuidades] == [
        (1, TipoDiscontinuidad.INFINITA)
    ]
    (horizontal,) = e.asintotas
    assert (horizontal.pendiente.exacto, horizontal.ordenada.exacto) == (0, 0)
    assert horizontal.en_menos_infinito and horizontal.en_mas_infinito
    assert intervalos(e.recorrido) == [(-oo, 0, False, False), (0, oo, False, False)]


def test_discontinuidad_evitable() -> None:
    e = estudio("(x^2 - 1)/(x - 1)")
    (d,) = e.discontinuidades
    assert (d.x.exacto, d.tipo, d.valor) == (1, TipoDiscontinuidad.EVITABLE, None)
    assert d.limite_izquierda.exacto == d.limite_derecha.exacto == 2
    assert exactos(e.raices) == [-1]
    assert e.verticales == ()
    assert intervalos(e.recorrido) == [(-oo, 2, False, False), (2, oo, False, False)]


def test_logaritmo() -> None:
    e = estudio("ln(x)")
    assert intervalos(e.dominio) == [(0, oo, False, False)]
    assert exactos(e.raices) == [1]
    assert [(v.x.exacto, v.limite_izquierda, v.limite_derecha.exacto) for v in e.verticales] == [
        (0, None, -oo)
    ]
    assert e.corte_y is None
    assert e.asintotas == ()


def test_exponencial() -> None:
    e = estudio("e^x")
    (a,) = e.asintotas
    assert (a.pendiente.exacto, a.ordenada.exacto) == (0, 0)
    assert a.en_menos_infinito and not a.en_mas_infinito
    assert intervalos(e.recorrido) == [(0, oo, False, False)]
    assert (e.minimo.valor.exacto, e.minimo.alcance) == (0, Alcance.NO_ALCANZADO)


def test_seno() -> None:
    e = estudio("sen(x)")
    assert e.periodo.exacto == 2 * pi
    assert intervalos(e.dominio) == TODA
    assert exactos(e.raices) == [0, pi]
    assert (e.maximo.valor.exacto, e.maximo.alcance) == (1, Alcance.ALCANZADO)
    assert exactos(e.maximo.puntos) == [pi / 2]
    assert intervalos(e.recorrido) == [(-1, 1, True, True)]
    assert e.simetria is Simetria.IMPAR
    assert e.asintotas == ()


def test_valor_absoluto() -> None:
    e = estudio("abs(x)")
    assert e.discontinuidades == ()
    (d,) = e.no_derivables
    assert (d.x.exacto, d.derivada_izquierda.exacto, d.derivada_derecha.exacto) == (0, -1, 1)
    assert (e.minimo.valor.exacto, exactos(e.minimo.puntos)) == (0, [0])
    assert extremos(e) == [(0, 0, False)]
    assert e.simetria is Simetria.PAR


def test_salto_entre_tramos() -> None:
    e = estudio(tramo("x^2", b=0), tramo("x + 1", a=0, con_a=True))
    (u,) = e.uniones
    assert (u.x.exacto, u.valor.exacto) == (0, 1)
    assert (u.limite_izquierda.exacto, u.limite_derecha.exacto) == (0, 1)
    assert not u.continua and not u.derivabilidad.derivable
    assert u.derivabilidad.derivada_izquierda is None
    assert u.derivabilidad.derivada_derecha.exacto == 1
    assert [d.tipo for d in e.discontinuidades] == [TipoDiscontinuidad.SALTO]
    assert intervalos(e.dominio) == TODA
    assert (e.minimo.valor.exacto, e.minimo.alcance) == (0, Alcance.NO_ALCANZADO)


def test_supremo_e_infimo_no_alcanzados() -> None:
    e = estudio(tramo("x", 0, 1))
    assert (e.maximo.valor.exacto, e.maximo.alcance) == (1, Alcance.NO_ALCANZADO)
    assert (e.minimo.valor.exacto, e.minimo.alcance) == (0, Alcance.NO_ALCANZADO)
    assert intervalos(e.dominio) == intervalos(e.recorrido) == [(0, 1, False, False)]


def test_sin_raices_reales() -> None:
    e = estudio("x^2 + 1")
    assert e.raices == ()
    assert Apartado.RAICES not in e.aproximados


def test_tramos_con_hueco_y_union_derivable() -> None:
    e = estudio(tramo("x^2", b=1), tramo("2x - 1", 1, 2, True, True), tramo("5", 3, 4))
    (u,) = e.uniones
    assert u.continua and u.derivabilidad.derivable
    assert u.derivabilidad.derivada_izquierda.exacto == 2
    assert intervalos(e.dominio) == [(-oo, 2, False, True), (3, 4, False, False)]
    assert [(d.x.exacto, d.tipo) for d in e.discontinuidades] == [
        (3, TipoDiscontinuidad.EXTREMO), (4, TipoDiscontinuidad.EXTREMO),
    ]


def test_tangente() -> None:
    e = estudio("tan(x)")
    assert e.periodo.exacto == pi
    assert intervalos(e.dominio) == [(-pi / 2, pi / 2, False, False)]
    assert e.repeticiones[0].hacia_izquierda and e.repeticiones[0].hacia_derecha
    assert exactos(e.raices) == [0]
    assert [v.x.exacto for v in e.verticales] == [-pi / 2]


def test_periodica_en_media_recta() -> None:
    e = estudio(tramo("sen(x)", a=0, con_a=True))
    assert e.periodo is None
    (r,) = e.repeticiones
    assert r.hacia_derecha and not r.hacia_izquierda
    assert intervalos(e.dominio) == [(0, oo, True, False)]
    assert exactos(e.raices) == [0, pi, 2 * pi]


def test_asintotas_oblicuas_distintas() -> None:
    e = estudio("raiz(x^2 + 1)")
    assert [(a.pendiente.exacto, a.ordenada.exacto, a.en_mas_infinito) for a in e.asintotas] == [
        (-1, 0, False), (1, 0, True),
    ]


def test_tangente_vertical() -> None:
    e = estudio("raiz(x; 3)")
    assert intervalos(e.dominio) == TODA
    (d,) = e.no_derivables
    assert d.derivada_izquierda.exacto == d.derivada_derecha.exacto == oo
    assert [p.x.exacto for p in e.inflexiones] == [0]
    assert e.extremos == ()


def test_constante_con_un_hueco() -> None:
    e = estudio("x/x")
    assert intervalos(e.dominio) == [(-oo, 0, False, False), (0, oo, False, False)]
    assert intervalos(e.recorrido) == [(1, 1, True, True)]
    assert intervalos(e.maximo.intervalos) == intervalos(e.dominio)


def test_raiz_sin_expresion_exacta() -> None:
    e = estudio("x^5 - x - 1")
    (r,) = e.raices
    assert not r.es_exacto
    assert r.aproximado == pytest.approx(1.1673039782614187)


def test_infinitos_extremos_sin_periodo() -> None:
    e = estudio("x*sen(x)")
    assert e.limitado
    assert e.maximo.alcance is e.minimo.alcance is Alcance.NO_ACOTADA
    assert e.simetria is Simetria.PAR
    assert any(r.aproximado == pytest.approx(math.pi) for r in e.raices)


def test_sin_tiempo_para_sympy_el_estudio_es_aproximado(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limite_tiempo, "LIMITE_S", 0.0)
    e = estudio("x^2 - 2")
    assert [r.aproximado for r in e.raices] == pytest.approx([-math.sqrt(2), math.sqrt(2)])
    assert not any(r.es_exacto for r in e.raices)
    assert e.minimo.valor.aproximado == pytest.approx(-2)
    assert e.minimo.alcance is Alcance.ALCANZADO
    assert {Apartado.RAICES, Apartado.MONOTONIA, Apartado.SIMETRIA} <= e.aproximados
    assert e.maximo.alcance is Alcance.NO_ACOTADA


def test_expresion_que_agota_a_sympy(monkeypatch: pytest.MonkeyPatch) -> None:
    agotados: list[str] = []

    class Vigilado(limite_tiempo.Ejecutor):
        def ejecutar(self, funcion, *argumentos, limite=None):
            try:
                return super().ejecutar(funcion, *argumentos, limite=limite)
            except limite_tiempo.TiempoAgotado:
                agotados.append(funcion.__name__)
                raise

    ejecutor = Vigilado(simbolico.__name__)
    monkeypatch.setattr(simbolico, "_ejecutor", ejecutor)
    texto = "exp(sen(x^2))*ln(x^4 + cos(x) + 3)/raiz(x^2 + tan(x)^2 + 1; 5)"
    e = estudiar(Funcion((tramo(texto),)))
    ejecutor.cerrar()
    assert agotados
    assert Apartado.MONOTONIA in e.aproximados
    assert e.corte_y.aproximado == pytest.approx(math.log(4))


def test_dominio_periodico_con_extremos_incluidos() -> None:
    e = estudio("raiz(sen(x))")
    assert intervalos(e.dominio) == [(0, pi, True, True)]
    assert intervalos(e.recorrido) == [(0, 1, True, True)]
    assert e.discontinuidades == ()


def test_sin_inflexiones_falsas_junto_a_un_polo() -> None:
    e = estudio("(x^4 + 1)/(x^2 - 1)")
    assert e.inflexiones == ()
    assert [v.x.exacto for v in e.verticales] == [-1, 1]
    assert [r.punto.x.aproximado for r in e.extremos] == pytest.approx(
        [-math.sqrt(1 + math.sqrt(2)), 0, math.sqrt(1 + math.sqrt(2))]
    )


def test_un_solo_punto_y_dominio_vacio() -> None:
    assert intervalos(estudio("raiz(x - 1) + raiz(1 - x)").dominio) == [(1, 1, True, True)]
    vacio = estudio("ln(-x^2 - 1)")
    assert vacio.dominio == vacio.recorrido == () and vacio.maximo is None
