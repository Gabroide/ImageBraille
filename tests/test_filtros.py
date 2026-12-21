"""Filtros de líneas: uno por filtro, combinación, manuales y preajustes."""

import time

import pytest

from imabraille.nucleo.filtros import (
    PREAJUSTES,
    OpcionesFiltro,
    Situacion,
    filtrar,
    motivo_descarte,
)
from imabraille.nucleo.linea import Color, Linea, Orientacion
from imabraille.nucleo.trazado import ModoDeteccion

# 0,5 mm por píxel: 20 px son 10 mm.
ESCALA = 0.5


def hacer(identificador: str, **cambios: object) -> Linea:
    datos = dict(
        identificador=identificador,
        puntos=((0, 0), (20, 0)),
        cerrada=False,
        longitud_px=20.0,
        grosor_px=3.0,
        contraste=60.0,
        color=Color.NEGRO_GRIS,
        orientacion=Orientacion.HORIZONTAL,
        exterior=True,
    )
    datos.update(cambios)
    return Linea(**datos)


def ids(lineas: list[Linea]) -> list[str]:
    return [linea.identificador for linea in lineas]


def test_por_defecto_solo_quita_ruido_de_3_mm() -> None:
    lineas = [hacer("larga"), hacer("ruido", longitud_px=5.0), hacer("justa", longitud_px=6.0)]
    assert ids(filtrar(lineas, OpcionesFiltro(), ESCALA)) == ["larga", "justa"]
    assert motivo_descarte(lineas[1], OpcionesFiltro(), ESCALA) == "Más corta de 3 mm"


def test_longitud_minima_en_mm() -> None:
    lineas = [hacer("a", longitud_px=20.0), hacer("b", longitud_px=30.0)]
    assert ids(filtrar(lineas, OpcionesFiltro(longitud_min_mm=12), ESCALA)) == ["b"]


def test_grosor_minimo_y_maximo() -> None:
    lineas = [hacer("fina", grosor_px=1.0), hacer("media", grosor_px=4.0), hacer("gruesa", grosor_px=9.0)]
    opciones = OpcionesFiltro(grosor_min_px=2, grosor_max_px=6)
    assert ids(filtrar(lineas, opciones, ESCALA)) == ["media"]
    assert motivo_descarte(lineas[0], opciones, ESCALA) == "Más fina de 2 px"
    assert motivo_descarte(lineas[2], opciones, ESCALA) == "Más gruesa de 6 px"


def test_contraste_minimo() -> None:
    lineas = [hacer("tenue", contraste=10.0), hacer("fuerte", contraste=80.0)]
    assert ids(filtrar(lineas, OpcionesFiltro(contraste_min=30), ESCALA)) == ["fuerte"]


def test_orientacion_multiple() -> None:
    lineas = [hacer(o.value, orientacion=o) for o in Orientacion]
    opciones = OpcionesFiltro(orientaciones=frozenset({Orientacion.VERTICAL, Orientacion.CURVA}))
    assert ids(filtrar(lineas, opciones, ESCALA)) == ["vertical", "curva"]
    assert motivo_descarte(lineas[0], opciones, ESCALA) == "Orientación horizontal excluida"


def test_color_multiple() -> None:
    lineas = [hacer(c.value, color=c) for c in Color]
    opciones = OpcionesFiltro(colores=frozenset({Color.ROJO, Color.AZUL}))
    assert ids(filtrar(lineas, opciones, ESCALA)) == ["rojo", "azul"]


def test_situacion() -> None:
    lineas = [hacer("fuera", exterior=True), hacer("dentro", exterior=False)]
    assert ids(filtrar(lineas, OpcionesFiltro(situacion=Situacion.TODAS), ESCALA)) == ["fuera", "dentro"]
    assert ids(filtrar(lineas, OpcionesFiltro(situacion=Situacion.EXTERIORES), ESCALA)) == ["fuera"]
    assert ids(filtrar(lineas, OpcionesFiltro(situacion=Situacion.INTERIORES), ESCALA)) == ["dentro"]


def test_simplificacion_conserva_identificador_y_extremos() -> None:
    puntos = tuple((x, 0) for x in range(21))
    linea = hacer("recta", puntos=puntos)
    simple = filtrar([linea], OpcionesFiltro(tolerancia_mm=0.5), ESCALA)[0]
    assert simple.puntos == ((0, 0), (20, 0))
    assert simple.identificador == "recta" and simple.longitud_px == linea.longitud_px
    assert filtrar([linea], OpcionesFiltro(), ESCALA)[0].puntos == puntos


def test_simplificacion_respeta_la_tolerancia() -> None:
    puntos = ((0, 0), (10, 4), (20, 0))
    linea = hacer("pico", puntos=puntos)
    assert filtrar([linea], OpcionesFiltro(tolerancia_mm=1), ESCALA)[0].puntos == puntos
    assert filtrar([linea], OpcionesFiltro(tolerancia_mm=3), ESCALA)[0].puntos == ((0, 0), (20, 0))


def test_combinacion_de_dos_filtros_con_y() -> None:
    lineas = [
        hacer("roja_fuerte", color=Color.ROJO, contraste=80.0),
        hacer("roja_tenue", color=Color.ROJO, contraste=10.0),
        hacer("negra_fuerte", contraste=80.0),
    ]
    opciones = OpcionesFiltro(colores=frozenset({Color.ROJO}), contraste_min=30)
    assert ids(filtrar(lineas, opciones, ESCALA)) == ["roja_fuerte"]


def test_lo_manual_manda_sobre_los_filtros() -> None:
    lineas = [hacer("corta", longitud_px=2.0), hacer("larga"), hacer("otra")]
    manuales = {"corta": True, "larga": False}
    assert ids(filtrar(lineas, OpcionesFiltro(), ESCALA, manuales)) == ["corta", "otra"]
    assert motivo_descarte(lineas[1], OpcionesFiltro(), ESCALA, manuales) == "Desactivada a mano"
    assert motivo_descarte(lineas[0], OpcionesFiltro(), ESCALA, manuales) is None


def test_opciones_no_validas() -> None:
    with pytest.raises(ValueError):
        OpcionesFiltro(grosor_min_px=5, grosor_max_px=2)
    with pytest.raises(ValueError):
        OpcionesFiltro(contraste_min=120)
    with pytest.raises(ValueError):
        filtrar([], OpcionesFiltro(), 0)


def test_preajustes_con_nombre() -> None:
    assert list(PREAJUSTES) == ["Dibujo de líneas", "Diagrama o esquema", "Mapa", "Fotografía"]
    assert PREAJUSTES["Mapa"].filtro.modo is ModoDeteccion.BORDES
    assert PREAJUSTES["Fotografía"].preproceso.suavizado_px == 5


def test_filtrar_es_casi_instantaneo() -> None:
    lineas = [hacer(str(i), longitud_px=float(i % 40), contraste=float(i % 100)) for i in range(5000)]
    inicio = time.perf_counter()
    filtrar(lineas, OpcionesFiltro(contraste_min=20, tolerancia_mm=0.5), ESCALA)
    assert time.perf_counter() - inicio < 0.2
