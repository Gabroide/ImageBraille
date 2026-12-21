"""Ventana automática, paso de las marcas, escala y validación."""

import math

import pytest
from sympy import Integer, oo

from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Limite, Tramo
from imabraille.nucleo.funciones.ventana import (
    MAX_MARCAS, ErrorVentana, Escala, Ventana, comprobar_ventana, con_misma_escala,
    crear_ventana, elegir_paso, marcas, ventana_automatica,
)
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")


def automatica(*tramos: Tramo | str) -> Ventana:
    funcion = Funcion(tuple(
        t if isinstance(t, Tramo) else Tramo(interpretar(t)) for t in tramos
    ))
    ventana = ventana_automatica(Grafica.de(funcion), ((e := estudiar(funcion)),), PAGINA)
    comprobar_ventana(ventana, e, PAGINA)
    return ventana


def test_minimo_y_valores_de_la_funcion() -> None:
    v = automatica("x^2 - 4")
    assert (v.x_min, v.x_max, v.paso_x) == (-5, 5, 1)
    assert v.y_min <= -4 and v.y_max >= 21


def test_incluye_los_puntos_con_margen() -> None:
    v = automatica("(x - 40)*(x + 2)")
    assert v.x_min <= -5 and v.x_max >= 40 + 0.15 * 45


def test_cerca_de_una_asintota_se_descartan_valores() -> None:
    v = automatica("1/x")
    assert 5 <= v.y_max <= 20 and v.y_min == -v.y_max


def test_periodicas() -> None:
    v = automatica("sen(x)")
    assert v.x_max - v.x_min >= 4 * math.pi
    corta = automatica("sen(100x)")
    assert 2 <= (corta.x_max - corta.x_min) / (2 * math.pi / 100) <= 8
    media = automatica(Tramo(interpretar("sen(x)"), Limite(Integer(0), True), Limite(oo)))
    assert media.x_min < 0 and media.x_max >= 4 * math.pi


def test_infinitos_puntos_sin_periodo() -> None:
    v = automatica("x*sen(x)")
    assert v.x_max - v.x_min < 50


def test_dominio_vacio() -> None:
    v = automatica("ln(-x^2 - 1)")
    assert (v.x_min, v.x_max, v.y_min, v.y_max) == (-5, 5, -5, 5)


@pytest.mark.parametrize("ancho", [1e-5, 0.3, 1, 7, 19, 21, 99, 12345, 1e12])
def test_paso(ancho: float) -> None:
    paso = elegir_paso(-ancho / 3, ancho, 84)
    cifra = paso / 10 ** math.floor(math.log10(paso) + 1e-9)
    assert min(abs(cifra - c) for c in (1, 2, 5)) < 1e-6
    assert 1 <= len(marcas(-ancho / 3, ancho, paso)) <= MAX_MARCAS
    assert paso * 84 / (ancho * 4 / 3) >= 3


def test_escala_centrada_y_ejes_en_el_borde() -> None:
    malla = MallaPuntos(PAGINA)
    escala = Escala(Ventana(-5, 5, -5, 5, 1, 1), PAGINA)
    assert (escala.puntos_x, escala.puntos_y) == (84, 126)
    assert escala.a_punto(-5, 5, malla) == (5, 4)
    assert escala.a_punto(0, 0, malla) == (68, 46)
    assert escala.a_punto(5, -5, malla) == (131, 88)
    assert escala.mm_por_unidad_x == pytest.approx(16.8)
    fuera = Escala(Ventana(2, 5, -8, -1, 1, 1), PAGINA)
    assert (fuera.x_del_eje_y, fuera.y_del_eje_x) == (2, -1)


def test_misma_escala_amplia_un_eje() -> None:
    v = con_misma_escala(Ventana(-5, 5, -5, 5, 1, 1), PAGINA)
    escala = Escala(v, PAGINA)
    assert escala.mm_por_unidad_x == pytest.approx(escala.mm_por_unidad_y)
    assert v.x_min == pytest.approx(-5) and v.y_max == pytest.approx(7.5)
    assert v.paso_x == v.paso_y


@pytest.mark.parametrize("rango", [
    (5, -5, -5, 5), (1, 1, -5, 5), (0, math.inf, -5, 5), (-5, 5, math.nan, 5),
    (1e9, 1e9 + 1, -5, 5),
])
def test_rangos_no_validos(rango: tuple[float, float, float, float]) -> None:
    with pytest.raises(ErrorVentana):
        crear_ventana(*rango, PAGINA)


def test_ventanas_que_no_se_pueden_leer() -> None:
    funcion = Funcion((Tramo(interpretar("sen(x)")),))
    estudio = estudiar(funcion)
    with pytest.raises(ErrorVentana, match="paso"):
        crear_ventana(-5, 5, -5, 5, PAGINA, paso_x=-1)
    with pytest.raises(ErrorVentana, match="paso mayor, por ejemplo 1$"):
        comprobar_ventana(crear_ventana(-5, 5, -5, 5, PAGINA, paso_x=0.1), estudio, PAGINA)
    with pytest.raises(ErrorVentana, match="periodos"):
        comprobar_ventana(crear_ventana(-100, 100, -5, 5, PAGINA), estudio, PAGINA)
    pequena = Pagina(130, 120, 2.5, 35, 35, 35, 35)
    with pytest.raises(ErrorVentana, match="pequeña"):
        comprobar_ventana(Ventana(-5, 5, -5, 5, 5, 5), estudio, pequena)
