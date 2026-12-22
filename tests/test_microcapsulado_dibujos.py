"""Papel microcapsulado: gráficas, figuras, estadística, dibujos sin geometría y varias hojas."""

import numpy as np
import pytest

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.estadistica.datos import leer_texto
from imabraille.nucleo.estadistica.graficos import OpcionesGrafico, TipoGrafico, dibujar_grafico
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.grafica import GraficaTactil, OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Tramo
from imabraille.nucleo.funciones.ventana import crear_ventana
from imabraille.nucleo.geometria.elementos import Poligono, Punto, TipoPoligono
from imabraille.nucleo.geometria.figura import Figura, dibujar_figura
from imabraille.nucleo.hojas.ajustes import OpcionesMontaje
from imabraille.nucleo.hojas.division import Cuadricula, PaginaGrande
from imabraille.nucleo.hojas.montaje import montar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.microcapsulado import componer
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region, Trama
from imabraille.nucleo.vectorial import TipoSimbolo, TipoTrazo, Vectores, partes_en
from imabraille.nucleo.legibilidad.origen import MapaOrigen, Registro
from test_microcapsulado import PAGINA, _abrir, _en, _negro


def _pagina(vectores: Vectores, puntos=(), pagina: Pagina = PAGINA, **campos) -> PaginaGrafica:
    malla = MallaPuntos(pagina).con_puntos(puntos)
    return PaginaGrafica(malla, origen=MapaOrigen(vectorial=vectores.vectorial(malla)), **campos)


# Dibujos calculados.
def _grafica(*expresiones: str, pagina: Pagina = PAGINA) -> GraficaTactil:
    modelo = Grafica.de(*(Funcion((Tramo(interpretar(e)),)) for e in expresiones))
    return dibujar(
        modelo, [estudiar(c.funcion) for c in modelo.curvas], crear_ventana(-6, 6, -5, 7, pagina),
        OpcionesGrafica(cuadricula=True), pagina)


def test_grafica_con_curvas_simbolos_y_claves() -> None:
    grafica = _grafica("x/2+3", "x^2/2-3")
    vectorial = grafica.origen.vectorial
    assert {t.tipo for t in vectorial.trazos} == {TipoTrazo.CONTINUA, TipoTrazo.DISCONTINUA}
    assert len(vectorial.simbolos) == sum(p.dibujado for p in grafica.puntos)
    assert [c.texto for c in vectorial.claves] == [c.texto for c in grafica.claves]
    assert vectorial.sueltos and vectorial.generados == set(
        map(tuple, np.argwhere(grafica.malla.matriz).tolist()))
    documento, avisos = _abrir([PaginaGrafica(grafica.malla, origen=grafica.origen)])
    negro = _negro(documento[0])
    x, y = grafica.escala.a_mm(np.array([-4.5]), np.array([0.75]))[0]
    assert _en(negro, x, y)  # sobre la recta, en su sitio exacto
    assert any("rombos" in a for a in avisos)


def test_asintota_apartada_de_la_curva() -> None:
    grafica = _grafica("1/(x-2)+1")
    asintotas = [t for t in grafica.origen.vectorial.trazos if t.tipo is TipoTrazo.ASINTOTA]
    assert asintotas
    curva = np.vstack(grafica.curva)
    for trazo in asintotas:
        for punto in trazo.mm:
            assert np.hypot(*(curva - punto).T).min() > PAGINA.distancia_mm / 2


def test_figura_con_marcas_y_estadistica() -> None:
    triangulo = Poligono(
        TipoPoligono.TRIANGULO, (Punto(0, 0, "A"), Punto(4, 0, "B"), Punto(0, 4, "C")),
        marcar_vertices=True, trama=Trama.VERTICAL)
    figura = dibujar_figura(Figura((triangulo,)), PAGINA)
    vectorial = figura.origen.vectorial
    assert [s.tipo for s in vectorial.simbolos] == [TipoSimbolo.INCLUIDO] * 3
    assert len(vectorial.regiones) == 1 and len(vectorial.claves) >= 3
    datos = leer_texto("Curso;Chicos;Chicas\nPrimero;12;14\nSegundo;10,5;9")
    paginas = [PaginaGrafica(figura.malla, origen=figura.origen)]
    for tipo in (TipoGrafico.BARRAS, TipoGrafico.LINEAS, TipoGrafico.SECTORES):
        grafico = dibujar_grafico(datos, OpcionesGrafico(tipo), PAGINA)
        assert grafico.origen.vectorial.trazos
        paginas.append(PaginaGrafica(grafico.malla, origen=grafico.origen))
    documento, _ = _abrir(paginas)
    assert len(documento) == 4 and all(_negro(hoja).any() for hoja in documento)


def test_dibujo_sin_geometria_une_sus_lineas() -> None:
    registro = Registro()
    camino = [(30, c) for c in range(10, 60)]
    registro.linea("a", "la línea", camino)
    malla = MallaPuntos(PAGINA).con_puntos([*camino, (60, 30)])
    origen = registro.mapa(malla.con_puntos(()))
    assert origen.vectorial is None
    negro = _negro(_abrir([PaginaGrafica(malla, origen=origen)])[0][0])
    assert _en(negro, 21, 60) and _en(negro, 60, 120) and not _en(negro, 61, 120)


def test_partes_en_la_mascara() -> None:
    mascara = np.zeros((20, 40), bool)
    mascara[5, 10:21] = True
    parte, = partes_en(np.array([(0.0, 10.0), (70.0, 10.0)]), mascara, 2.0)
    assert parte[0, 0] == pytest.approx(19, abs=0.3) and parte[-1, 0] == pytest.approx(41, abs=0.3)


# Varias hojas.
def test_varias_hojas_en_varias_paginas() -> None:
    grande = PaginaGrande.para_hojas(PAGINA, Cuadricula(1, 2))
    ancho = (grande.columnas - 1) * grande.distancia_mm
    vectores, y = Vectores(), 101.0
    camino = [(50, c) for c in range(grande.columnas)]
    vectores.trazo(np.array([(0.0, y), (ancho, y)]), camino)
    cuadrado = ((20.0, 120.0), (ancho - 20, 120.0), (ancho - 20, 180.0), (20.0, 180.0))
    vectores.region(Region("r", cuadrado, trama=Trama.VERTICAL, origen=OrigenRegion.GRAFICA))
    grafica = _pagina(vectores, camino, grande)
    montaje = montar(grafica, OpcionesMontaje(), Tabla.ESPANOL, "prueba")
    documento, _ = _abrir(montaje.paginas)
    assert len(documento) == len(montaje.paginas)
    hojas = [h for h in montaje.paginas if isinstance(h, PaginaGrafica)][-2:]
    for hoja, zona, en_pdf in zip(
        hojas, (h.zona for h in montaje.division.hojas), list(documento)[-2:]
    ):
        negro, final = _negro(en_pdf), (zona.columna1 - zona.columna0) * 2
        assert _en(negro, 1, y) and _en(negro, final - 1, y)
        assert not _en(negro, final + 3, y)
        # Las rayas siguen el mismo ritmo en la malla grande.
        xs = {round(x / 2) + zona.columna0 for (x, _), _ in componer(
            hoja, Tabla.ESPANOL, 1.0, True).rayas}
        assert xs and all(x % 3 == 0 for x in xs)
