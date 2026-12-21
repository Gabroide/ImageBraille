"""Asistente de estadística sin abrir ventanas: importación, resumen leído, pasos y proyecto."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openpyxl import Workbook

from imabraille.gui.estadistica.recorrido_estadistica import Paso, RecorridoEstadistica
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.i18n import CASTELLANO, contenido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.estadistica.datos import ErrorEstadistica, leer_archivo, leer_texto
from imabraille.nucleo.estadistica.entrada import (
    TEXTO, DatosEscritos, PrimeraLinea, describir_datos, importar,
)
from imabraille.nucleo.estadistica.estado import (
    INTERVALOS, DatosGrafico, EstadoEstadistica, ModoIntervalos, terminar_grafico,
)
from imabraille.nucleo.estadistica.graficos import TipoGrafico
from imabraille.nucleo.estadistica.informe import componer_grafico, redactar_grafico
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos
from imabraille.nucleo.funciones.informe import como_texto
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import ProyectoNoValido, abrir_proyecto, guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
CLASES = "Curso;Chicos;Chicas\nPrimero;12;14\nSegundo;10,5;9\nTercero;8;13"


def _recorrido(texto: str = CLASES, **grafico) -> RecorridoEstadistica:
    """En el paso de las opciones, con los datos ya leídos."""
    r = RecorridoEstadistica(PAGINA)
    r.escritos = DatosEscritos(texto)
    assert r.avanzar() == {}
    r.elegir(replace(r.grafico, **grafico))
    return r


def _libro(ruta: Path, *filas: tuple) -> Path:
    libro = Workbook()
    for fila in filas:
        libro.active.append(fila)
    libro.save(ruta)
    return ruta


# Datos

@pytest.mark.parametrize(("texto", "resumen"), [
    ("Mes;Chicos;Chicas\n" + "\n".join(f"m{i};{i};2" for i in range(12)),
     "12 datos, 2 series: Chicos, Chicas"),
    ("a;1", "1 dato, 1 serie"), ("Día;Ventas\na;1\nb;2", "2 datos, 1 serie: Ventas"),
    ("a;1;2\nb;3;4", "2 datos, 2 series: serie 1, serie 2"), ("1\n2\n3", "3 datos, 1 serie"),
    ("rojo\nazul\nrojo", "3 datos de texto, 2 distintos"),
])
def test_resumen_leido(texto: str, resumen: str) -> None:
    r = RecorridoEstadistica(PAGINA)
    r.escritos = DatosEscritos(texto)
    assert r.resumen_leido() == resumen


def test_primera_linea() -> None:
    lista = "Color\nrojo\nazul"
    assert len(DatosEscritos(lista).leer().categorias) == 3
    datos = DatosEscritos(lista, PrimeraLinea.TITULOS).leer()
    assert datos.nombre_categorias == "Color" and datos.categorias == ("rojo", "azul")
    with pytest.raises(ErrorDatos, match="línea 1, columna 2: «Chicos» no es un número"):
        DatosEscritos(CLASES, PrimeraLinea.DATO).leer()


def test_importar_csv_conserva_el_texto_aunque_tenga_errores(tmp_path: Path) -> None:
    ruta = tmp_path / "datos.csv"
    ruta.write_bytes("Año;Niños\r\n2020;x".encode("cp1252"))
    assert importar(ruta) == DatosEscritos("Año;Niños\n2020;x")


@pytest.mark.parametrize("filas", [
    [("Curso", "Chicos", "Chicas"), ("Primero", 12, 14.5), ("Segundo", -3, 1234.567)],
    [("a; b", 1), ('con "comillas"', 2)],
    [(0.1, 2), (1.5, 1e15)],
    [(None, 2023, 2024), ("a", 1, 2)],
    [("Nota, final",), (1.234,), (5,)],
    [("García, Ana",), ("Ruiz, Luis",)],
    [("a;b",), ("c",)],
    [(1.5,), (2,), (3.25,)],
    [("x\ty", 1), ("z", 2)],
])
def test_un_xlsx_se_lee_igual_como_texto(tmp_path: Path, filas: list[tuple]) -> None:
    ruta = _libro(tmp_path / "datos.xlsx", *filas)
    leidos, directos = importar(ruta).leer(), leer_archivo(ruta)
    assert leidos.series == directos.series and leidos.abscisas == directos.abscisas
    assert leidos.nombre_categorias == directos.nombre_categorias
    assert [" ".join(c.split()) for c in directos.categorias] == list(leidos.categorias)


def test_xlsx_con_salto_de_linea_y_con_error(tmp_path: Path) -> None:
    ruta = _libro(tmp_path / "a.xlsx", ("uno\ndos", 1), ("tres", 2))
    assert importar(ruta).leer().categorias == ("uno dos", "tres")
    with pytest.raises(ErrorEstadistica, match="fila 2, columna B"):
        importar(_libro(tmp_path / "b.xlsx", ("a", 1), ("b", "x"), ("c", 3)))


# Pasos

def test_pasos() -> None:
    r = RecorridoEstadistica(PAGINA)
    assert r.titulo() == "Paso 1 de 3. Datos" and not r.empezado and not r.puede_volver
    assert r.avanzar() == {TEXTO: "No hay datos."}
    r.escritos = DatosEscritos("a;1\nb;x")
    assert r.avanzar() == {TEXTO: "En la línea 2, columna 2: «x» no es un número."}
    assert r.paso is Paso.DATOS and r.empezado
    r.escritos = DatosEscritos(CLASES)
    assert r.avanzar() == {} and r.titulo() == "Paso 2 de 3. Tipo de gráfico y opciones"
    assert r.avanzar() == {} and r.ultimo
    dibujado = r.terminado
    r.volver()
    assert r.avanzar() == {} and r.terminado is dibujado  # sin cambios no se repite


@pytest.mark.parametrize(("texto", "tipo", "motivo"), [
    ("a;1\nb;-2", TipoGrafico.SECTORES, "no admite valores negativos: b"),
    ("rojo\nazul", TipoGrafico.HISTOGRAMA, "necesita números"),
    ("a;1\nb;2", TipoGrafico.DISPERSION, "dos columnas de números"),
    ("a;1", TipoGrafico.LINEAS, "2 categorías o más"),
    ("\n".join(f"c{i};1" for i in range(40)), TipoGrafico.BARRAS, "demasiadas categorías"),
])
def test_no_se_termina_si_no_se_puede_dibujar(
    texto: str, tipo: TipoGrafico, motivo: str
) -> None:
    r = _recorrido(texto, tipo=tipo)
    assert motivo in r.avanzar()[GENERAL]
    assert r.paso is Paso.GRAFICO and r.terminado is None


@pytest.mark.parametrize(("modo", "texto", "error"), [
    (ModoIntervalos.NUMERO, "", "Falta escribir un valor"),
    (ModoIntervalos.NUMERO, "2,5", "entero"), (ModoIntervalos.NUMERO, "0", "mayor que 0"),
    (ModoIntervalos.NUMERO, "5000", "entre 1 y 1000"), (ModoIntervalos.ANCHO, "-1", "mayor que 0"),
    (ModoIntervalos.ANCHO, "x", "Debe ser un número"),
    (ModoIntervalos.ANCHO, "1/10^320", "demasiado pequeño"),
])
def test_intervalos_no_validos(modo: ModoIntervalos, texto: str, error: str) -> None:
    r = _recorrido(
        "1\n2\n3\n9", tipo=TipoGrafico.HISTOGRAMA, modo_intervalos=modo, intervalos=texto)
    assert error in r.avanzar()[INTERVALOS]
    r.elegir(replace(r.grafico, tipo=TipoGrafico.BARRAS))  # ya no cuentan
    assert r.avanzar() == {}


def test_intervalos() -> None:
    r = _recorrido("1\n2\n3\n9", tipo=TipoGrafico.HISTOGRAMA)
    for modo, texto, cuantos in (
        (ModoIntervalos.AUTOMATICOS, "x", 3), (ModoIntervalos.NUMERO, "4", 4),
        (ModoIntervalos.ANCHO, "2,5", 4),
    ):
        r.elegir(replace(r.grafico, modo_intervalos=modo, intervalos=texto))
        assert r.avanzar() == {}
        assert len(r.terminado.dibujo.intervalos.cuentas) == cuantos
        r.volver()


def test_series() -> None:
    r = _recorrido("a;1;2;3\nb;4;5;6")
    assert [r.nombre_series(g) for g in r.series_posibles()] == [
        "todas", "serie 1, serie 2", "serie 1, serie 3", "serie 2, serie 3",
        "serie 1", "serie 2", "serie 3"]
    r.elegir(replace(r.grafico, series=(1, 2)))
    assert r.avanzar() == {}
    assert [s.nombre for s in r.terminado.dibujo.datos.series] == ["serie 2", "serie 3"]
    r.volver()
    # Los sectores solo admiten una: se propone la primera.
    r.elegir(replace(r.grafico, tipo=TipoGrafico.SECTORES))
    assert r.grafico.series == (0,) and len(r.series_posibles()) == 3
    r.elegir(replace(r.grafico, series=(2,)))
    assert r.avanzar() == {}
    assert r.terminado.dibujo.datos.series[0].valores == (3, 6)
    # Con otros datos, las elegidas pueden no existir.
    r.volver()
    r.volver()
    r.escritos = DatosEscritos("a;1\nb;2")
    assert r.avanzar() == {} and r.series_posibles() == [] and r.grafico.series == ()


def test_otros_y_tabla_de_datos() -> None:
    r = _recorrido("a;50;1\nb;47;1\nc;3;1", tipo=TipoGrafico.SECTORES)
    assert r.avanzar() == {} and "c" in r.terminado.dibujo.para_otros
    r.volver()
    r.elegir(replace(r.grafico, agrupar_otros=True))
    r.con_tabla = False
    assert r.avanzar() == {} and r.terminado.dibujo.en_otros == ("c",)
    titulos = [s.titulo for s in redactar_grafico(
        r.terminado.dibujo, CASTELLANO, r.terminado.estado.con_tabla)]
    assert "Datos" not in titulos and "Sectores" in titulos


# Proyecto e impresión

def _estado() -> EstadoEstadistica:
    return EstadoEstadistica(
        DatosEscritos("Año;a;b\n2020;3000000000;4\n2021;2500000000,5;5", PrimeraLinea.TITULOS),
        DatosGrafico(TipoGrafico.BARRAS_HORIZONTALES, (1,), ModoIntervalos.ANCHO, "2,5", True),
        False, PAGINA, Tabla.CATALAN, frozenset({(3, 4)}), frozenset({(0, 0), (10, 11)}))


def test_proyecto_version_8(tmp_path: Path) -> None:
    ruta, estado = tmp_path / "grafico.imabraille", _estado()
    guardar_proyecto(estado, ruta)
    with zipfile.ZipFile(ruta) as archivo:
        assert archivo.namelist() == ["proyecto.json"]
        assert json.loads(archivo.read("proyecto.json"))["version"] == 8
    abierto = abrir_proyecto(ruta)
    assert abierto == estado
    original, repetido = terminar_grafico(estado).dibujo, terminar_grafico(abierto).dibujo
    assert np.array_equal(original.malla.matriz, repetido.malla.matriz)
    assert original.malla.contar() > 0


@pytest.mark.parametrize(("parte", "cambio"), [
    ("escritos", {"texto": "a;1\nb;x"}), ("escritos", {"primera": "otra"}),
    ("grafico", {"tipo": "anillo"}), ("grafico", {"series": [5]}),
    ("grafico", {"series": [1, 0]}),
    ("grafico", {"tipo": "histograma", "series": [0], "intervalos": "x"}),
    ("grafico", {"sobra": 1}),
])
def test_proyecto_danado(tmp_path: Path, parte: str, cambio: dict) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(_estado(), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        contenido = json.loads(archivo.read("proyecto.json"))
    contenido["estado"][parte] |= cambio
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("proyecto.json", json.dumps(contenido))
    with pytest.raises(ProyectoNoValido, match="datos no válidos"):
        abrir_proyecto(ruta)


def test_de_un_csv_a_la_impresora(tmp_path: Path) -> None:
    ruta = tmp_path / "clases.csv"
    ruta.write_text(CLASES, encoding="utf-8")
    r = RecorridoEstadistica(PAGINA)
    r.escritos = importar(ruta)
    assert r.avanzar() == {} and r.avanzar() == {}
    dibujo = r.terminado.dibujo
    assert len(dibujo.regiones) == 6  # 3 grupos de 2 barras
    paginas = componer_grafico(dibujo, r.tabla, con_tabla=r.con_tabla)
    trabajo = decodificar(generar_documento(paginas, PAGINA))
    assert len(trabajo.paginas) == len(paginas) > 1
    assert np.array_equal(trabajo.a_paginas(PAGINA)[-1].malla.matriz, dibujo.malla.matriz)
    assert "Resumen de Chicas" in como_texto(redactar_grafico(dibujo))
    assert describir_datos(dibujo.datos) == describir_datos(leer_texto(CLASES))
