"""Varias hojas en la interfaz, sin ventana: resumen, paso entre hojas, proceso, proyecto y prueba."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.__main__ import main
from imabraille.gui.hojas import division_de, texto_reparto
from imabraille.impresion.decodificador import decodificar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.estadistica.entrada import DatosEscritos, PrimeraLinea
from imabraille.nucleo.estadistica.estado import DatosGrafico, EstadoEstadistica, terminar_grafico
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.hojas.ajustes import AjustesHojas, OpcionesMontaje, tamano_util
from imabraille.nucleo.hojas.division import Cuadricula, ErrorHojas, PaginaGrande, dividir
from imabraille.nucleo.hojas.montaje import montar, montar_paginas
from imabraille.nucleo.hojas.recorrido import anuncio, centro, hoja_de, hoja_vecina, resumir
from imabraille.nucleo.pagina import DISTANCIAS_MM, Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import (
    EstadoProyecto, Proyecto, ProyectoNoValido, abrir_proyecto, guardar_proyecto,
)

A4 = Pagina.desde_formato("A4")
AJUSTES = AjustesHojas(*tamano_util(A4), filas=2, columnas=3)


def _imagen() -> np.ndarray:
    imagen = np.full((500, 400, 3), 255, np.uint8)
    cv2.rectangle(imagen, (20, 20), (380, 480), (0, 0, 0), 3)
    return imagen


# Resumen.
def test_resumen() -> None:
    texto = resumir(AJUSTES, A4)
    assert texto.startswith("6 hojas en 2 filas y 3 columnas, más guía e instrucciones. ")
    assert "1,9 veces lo que ocupa en una hoja" in texto
    sin_guia = replace(AJUSTES, columnas=1, opciones=OpcionesMontaje(guia=False))
    assert resumir(sin_guia, A4).startswith("2 hojas en 2 filas y 1 columna, más instrucciones. ")
    assert resumir(replace(AJUSTES, filas=1, columnas=1), A4).startswith("Una sola hoja")
    assert texto_reparto(None, A4) == "El dibujo va en una sola hoja."


@pytest.mark.parametrize(("escala", "hojas"), [(100, 1), (150, 4), (250, 9)])
def test_reparto_por_escala(escala: int, hojas: int) -> None:
    ajustes = replace(AJUSTES, escala_pct=escala)
    pagina = ajustes.pagina(A4)
    assert pagina.cuadricula.hojas == hojas
    assert tamano_util(pagina)[0] >= ajustes.ancho_mm * escala / 100 - 1e-6


def test_ajustes_que_no_valen() -> None:
    for cambio in ({"escala_pct": 99}, {"escala_pct": 301}, {"ancho_mm": -1.0}):
        with pytest.raises(ErrorHojas):
            replace(AJUSTES, **cambio)
    for cambio in ({"filas": 4}, {"solape_mm": 16.0}, {"escala_pct": 300}):
        with pytest.raises(ErrorHojas):
            resumir(replace(AJUSTES, **cambio), A4)


# Paso entre hojas.
def test_paso_de_hoja_en_hoja() -> None:
    division = dividir(AJUSTES.pagina(A4))
    punto, anuncios = (0, 0), []
    while (hoja := hoja_vecina(division, punto, 1)) is not None:
        anuncios.append(anuncio(division, hoja))
        punto = centro(hoja)
    assert anuncios[0] == "Hoja 2 de 6, fila 1, columna 2"
    assert anuncios[2] == "Hoja 4 de 6, fila 2, columna 1"
    assert len(anuncios) == 5 and hoja_de(division, punto).numero == 6
    assert hoja_vecina(division, punto, -1).numero == 5
    assert hoja_vecina(division, (0, 0), -1) is None


@pytest.mark.parametrize("distancia", DISTANCIAS_MM)
@pytest.mark.parametrize("solape", [0, 15])
def test_el_centro_es_de_su_hoja(distancia: float, solape: float) -> None:
    hoja = Pagina.desde_formato("A4", distancia_mm=distancia)
    division = dividir(PaginaGrande.para_hojas(hoja, Cuadricula(3, 3), solape))
    for parte in division.hojas:
        assert hoja_de(division, centro(parte)) == parte


def test_en_la_franja_vale_la_hoja_que_empieza() -> None:
    division = dividir(AJUSTES.pagina(A4))
    corte = division.cortes_columnas[0]
    assert hoja_de(division, (0, corte - 1)).numero == 1
    assert hoja_de(division, (0, corte)).numero == 2


# Proceso.
def test_proceso_repartido() -> None:
    proceso = Proceso(_imagen(), A4)
    ajustes = AjustesHojas(*proceso.tamano_en_hoja)
    grande = proceso.con_hojas(ajustes)
    assert grande.hoja == A4 and grande.tamano_en_hoja == proceso.tamano_en_hoja
    assert grande.encaje.mm_por_px > 1.7 * proceso.encaje.mm_por_px
    resultado = grande.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    division = division_de(grande, resultado)
    grafica = PaginaGrafica(resultado.malla, encaje=grande.encaje, origen=resultado.origen)
    assert division == montar(grafica).division and division.cuadricula == Cuadricula(2, 2)
    una = grande.con_hojas(None)
    assert una.hojas is None and una.pagina == A4 and una.encaje == proceso.encaje
    assert division_de(una, una.ejecutar(OpcionesPreproceso(), OpcionesFiltro())) is None


def test_otro_papel_conserva_el_reparto_si_se_puede() -> None:
    proceso = Proceso(_imagen(), A4)
    grande = proceso.con_hojas(AjustesHojas(*proceso.tamano_en_hoja))
    a3 = grande.con_pagina(Pagina.desde_formato("A3"))
    assert a3.hoja.ancho_mm == 297 and a3.pagina.cuadricula == Cuadricula(2, 2)
    assert a3.hojas.ancho_mm > grande.hojas.ancho_mm
    pequena = Pagina(130, 120, 2.5, 40, 40)
    assert grande.con_pagina(pequena).hojas is None


def test_las_paginas_de_texto_siguen_delante() -> None:
    leyenda, malla = PaginaTexto(((1,),)), Proceso(_imagen(), A4).con_hojas(AJUSTES).ejecutar(
        OpcionesPreproceso(), OpcionesFiltro()).malla
    paginas, _avisos = montar_paginas(
        [leyenda, PaginaGrafica(malla)], OpcionesMontaje(guia=False), Tabla.ESPANOL)
    assert paginas[0] is leyenda and isinstance(paginas[1], PaginaTexto)
    assert sum(isinstance(p, PaginaGrafica) for p in paginas) == 6


# Proyecto.
def _json(ruta: Path) -> dict:
    with zipfile.ZipFile(ruta) as archivo:
        return json.loads(archivo.read("proyecto.json"))


def test_proyecto_de_imagen(tmp_path: Path) -> None:
    datos, ruta = cv2.imencode(".png", _imagen())[1].tobytes(), tmp_path / "p.imabraille"
    fuera_de_una_hoja = frozenset({(A4.filas + 5, A4.columnas + 5)})
    estado = EstadoProyecto(
        "a.png", A4, OpcionesPreproceso(), OpcionesFiltro(), {}, frozenset(), fuera_de_una_hoja,
        hojas=replace(AJUSTES, opciones=OpcionesMontaje(guia=False)))
    guardar_proyecto(Proyecto(datos, estado), ruta)
    assert (_json(ruta)["version"], _json(ruta)["version_base"]) == (13, 1)
    abierto = abrir_proyecto(ruta)
    assert abierto.estado == estado
    proceso = abierto.crear_proceso()
    assert proceso.hojas == estado.hojas and proceso.edicion.anadidos == fuera_de_una_hoja
    assert proceso.pagina.cuadricula == Cuadricula(2, 3)
    with pytest.raises(ValueError, match="fuera de la página"):
        replace(estado, hojas=None)


@pytest.mark.parametrize("estado", [
    EstadoGrafica(
        (DatosFuncion((DatosTramo("cuadratica"),)),), (), A4, DatosVentana("-5", "5", "-5", "20", "1", "5"), OpcionesGrafica(),
        Tabla.ESPANOL, hojas=AJUSTES),
    EstadoEstadistica(
        DatosEscritos("a;1\nb;2", PrimeraLinea.DATO), DatosGrafico(), True, A4, Tabla.ESPANOL,
        hojas=AJUSTES)])
def test_proyecto_de_dibujo(
    tmp_path: Path, estado: EstadoGrafica | EstadoEstadistica
) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(estado, ruta)
    assert _json(ruta)["version"] == 13
    assert abrir_proyecto(ruta) == estado
    guardar_proyecto(replace(estado, hojas=None), ruta)
    assert _json(ruta)["version"] in (3, 8) and "hojas" not in _json(ruta)["estado"]
    assert abrir_proyecto(ruta) == replace(estado, hojas=None)


@pytest.mark.parametrize("base", [None, 2, 13, 99, "1"])
def test_version_base_no_valida(tmp_path: Path, base: object) -> None:
    ruta = tmp_path / "p.imabraille"
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("proyecto.json", json.dumps(
            {"version": 13, "version_base": base, "estado": {}}))
    with pytest.raises(ProyectoNoValido, match="datos no válidos"):
        abrir_proyecto(ruta)


def test_un_grafico_se_dibuja_en_la_pagina_grande() -> None:
    estado = EstadoEstadistica(
        DatosEscritos("a;1\nb;2", PrimeraLinea.DATO), DatosGrafico(), True, A4, Tabla.ESPANOL,
        hojas=AJUSTES)
    assert terminar_grafico(estado).dibujo.malla.columnas == AJUSTES.pagina(A4).columnas


# Prueba física.
@pytest.mark.parametrize("papel", ["A4", "A3"])
def test_orden_prueba_hojas(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], papel: str
) -> None:
    ruta = tmp_path / "hojas.ibe"
    assert main(["prueba-hojas", "--papel", papel, "--salida", str(ruta)]) == 0
    salida = capsys.readouterr().out
    assert "2 filas y 2 columnas" in salida and "Aviso" not in salida
    pagina = Pagina.desde_formato(papel, distancia_mm=2.5)
    paginas = decodificar(ruta.read_bytes()).a_paginas(pagina)
    assert sum(isinstance(p, PaginaGrafica) for p in paginas) == 5
