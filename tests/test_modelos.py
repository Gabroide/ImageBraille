"""Etapa 46: perfiles de los modelos Index V5, límites del papel, CH y modos DP."""

import re
from dataclasses import replace
from pathlib import Path

import pytest

from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import cabecera, generar_documento, generar_trabajos
from imabraille.impresion.modelos import MODELOS, Encuadernacion, buscar_modelo
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesImpresion,
    cargar_configuracion,
    guardar_configuracion,
)
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina, PaginaNoValida
from imabraille.nucleo.serializacion import DatosNoValidos, a_json, desde_json

TEXTO = PaginaTexto(((1, 2, 3),))


def _pagina(ancho: float, largo: float, modelo: str, margen: float = 10.0) -> Pagina:
    return Pagina(ancho, largo, 2.0, margen, margen, margen, margen, modelo)


def _dp(datos: bytes) -> int:
    return int(re.search(rb"DP(\d+)", datos).group(1))


def test_estan_los_cuatro_modelos_y_solo_la_everest_esta_verificada() -> None:
    assert {m.nombre for m in MODELOS.values()} == {
        "Everest-D V5", "Basic-D V5", "FanFold-D V5", "BrailleBox V5"}
    assert [m.clave for m in MODELOS.values() if m.verificado] == ["everest-d"]
    with pytest.raises(ValueError):
        buscar_modelo("perkins")


@pytest.mark.parametrize("clave", ["everest-d", "basic-d", "fanfold-d"])
def test_limites_de_cada_modelo(clave: str) -> None:
    modelo = buscar_modelo(clave)
    (ancho_min, ancho_max), (largo_min, largo_max) = modelo.ancho, modelo.largo
    alto = max(largo_min, 150)  # que quepa al menos una celda con los márgenes
    for ancho, largo in ((ancho_min, alto), (ancho_max, alto), (ancho_max, largo_max)):
        assert _pagina(ancho, largo, clave).modelo == clave
    for ancho, largo in ((ancho_min - 1, alto), (ancho_max + 1, alto), (ancho_max, largo_max + 1)):
        with pytest.raises(PaginaNoValida):
            _pagina(ancho, largo, clave)


def test_basic_d_acepta_320_mm_de_ancho_y_everest_no() -> None:
    assert _pagina(320, 300, "basic-d").ancho_mm == 320
    with pytest.raises(PaginaNoValida):
        _pagina(320, 300, "everest-d")
    with pytest.raises(PaginaNoValida):
        _pagina(210, 297, "brother")


def test_ch_limitado_al_maximo_del_modelo() -> None:
    assert _pagina(297, 420, "everest-d", margen=0).caracteres_por_linea == 47
    assert _pagina(297, 420, "everest-d", margen=10).caracteres_por_linea == 46
    assert _pagina(320, 300, "basic-d", margen=0).caracteres_por_linea == 49
    assert _pagina(297, 210, "braillebox", margen=0).caracteres_por_linea == 48
    assert b"CH47," in cabecera(_pagina(297, 420, "everest-d", margen=0), 1, 1)


def test_braillebox_solo_acepta_sus_papeles() -> None:
    for ancho, largo in ((297, 210), (279.4, 215.9), (279.4, 292.1)):
        assert _pagina(ancho, largo, "braillebox").ancho_mm == ancho
    for ancho, largo in ((210, 297), (297, 420), (280, 250)):
        with pytest.raises(PaginaNoValida):
            _pagina(ancho, largo, "braillebox")


@pytest.mark.parametrize(("clave", "encuadernacion", "una", "doble"), [
    ("everest-d", Encuadernacion.NORMAL, 1, 2),
    ("everest-d", Encuadernacion.CUADERNILLO, 8, 4),
    ("braillebox", Encuadernacion.CUADERNILLO, 8, 4),
    ("basic-d", Encuadernacion.NORMAL, 1, 2),
    ("basic-d", Encuadernacion.Z, 5, 3),
    ("fanfold-d", Encuadernacion.Z, 5, 3),
])
def test_dp_de_cada_modo(clave: str, encuadernacion: Encuadernacion, una: int, doble: int) -> None:
    pagina = _pagina(297, 210, clave)
    for doble_cara, esperado in ((False, una), (True, doble)):
        datos = generar_documento([TEXTO], pagina, 1, 1, doble_cara, encuadernacion)
        assert _dp(datos) == esperado
        assert decodificar(datos).dp == esperado
        assert decodificar(datos).doble_cara is doble_cara


def test_modos_que_el_modelo_no_tiene() -> None:
    with pytest.raises(ValueError):
        cabecera(_pagina(210, 297, "everest-d"), 1, 1, encuadernacion=Encuadernacion.Z)
    with pytest.raises(ValueError):
        cabecera(_pagina(210, 297, "basic-d"), 1, 1, encuadernacion=Encuadernacion.CUADERNILLO)


def test_la_hoja_del_cuadernillo_dobla_el_largo() -> None:
    assert _dp(cabecera(_pagina(210, 295, "everest-d"), 1, 1, True, Encuadernacion.CUADERNILLO)) == 4
    with pytest.raises(ValueError):  # la hoja tendría 596 mm de largo
        cabecera(_pagina(210, 298, "everest-d"), 1, 1, True, Encuadernacion.CUADERNILLO)
    with pytest.raises(ValueError):  # hoja de 279,4 × 431,8: no es la de 297 × 420
        cabecera(_pagina(279.4, 215.9, "braillebox"), 1, 1, False, Encuadernacion.CUADERNILLO)


def test_las_graficas_van_en_hojas_sueltas_a_una_cara() -> None:
    pagina = _pagina(297, 210, "braillebox")
    grafica = PaginaGrafica(MallaPuntos(pagina).con_puntos([(0, 0)]))
    with pytest.raises(ValueError):
        generar_documento([grafica], pagina, encuadernacion=Encuadernacion.CUADERNILLO)
    reparto = repartir([[TEXTO, TEXTO, grafica, TEXTO]], doble_cara=True)
    trabajos = generar_trabajos(reparto, pagina, 2, 1, Encuadernacion.CUADERNILLO)
    assert [_dp(t) for t in trabajos] == [4, 1, 8] * 2


def test_el_modelo_no_se_guarda_con_la_pagina() -> None:
    pagina = _pagina(320, 300, "basic-d")
    assert "modelo" not in a_json(pagina)
    with pytest.raises(DatosNoValidos):  # al leerla vale la Everest-D, que no admite 320 mm
        desde_json(Pagina, a_json(pagina))
    a4 = Pagina.desde_formato("A4", modelo="fanfold-d")
    assert desde_json(Pagina, a_json(a4)) == replace(a4, modelo="everest-d")


def test_cada_cola_recuerda_su_modelo(tmp_path: Path) -> None:
    impresion = OpcionesImpresion(
        cola="Index aula", modelo="basic-d", encuadernacion=Encuadernacion.Z,
        modelos_cola={"Index aula": "everest-d", "Index taller": "braillebox"})
    assert impresion.modelo_de("Index taller") == "braillebox"
    assert impresion.modelo_de("Otra") == "basic-d"
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(impresion=impresion)
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    assert OpcionesImpresion().modelo == "everest-d"
    with pytest.raises(ValueError):
        OpcionesImpresion(modelos_cola={"Index": "perkins"})
