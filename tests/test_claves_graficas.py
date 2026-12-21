"""Claves braille en la malla: letras, zona libre, guía, avisos, rombo, proceso y prueba física."""

from pathlib import Path

import numpy as np
import pytest

from imabraille.__main__ import main
from imabraille.gui.resumen_impresion import avisos_resultado
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.prueba_claves import prueba_claves
from imabraille.nucleo import proceso as modulo_proceso
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.claves_graficas import PUNTOS_GUIA, ROMBO, ClaveGrafica, dibujar_claves
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)


def _malla(*zonas: tuple[slice, slice], pagina: Pagina = PAGINA) -> MallaPuntos:
    """Malla con todos los puntos de cada zona."""
    malla = MallaPuntos(pagina)
    puntos = np.zeros((malla.filas, malla.columnas), dtype=bool)
    for zona in zonas:
        puntos[zona] = True
    for fila, columna in np.argwhere(puntos):
        malla.poner(int(fila), int(columna))
    return malla


def _nuevos(antes: MallaPuntos, despues: MallaPuntos) -> set[tuple[int, int]]:
    assert (despues.matriz | ~antes.matriz).all()  # no se borra nada
    return {(int(f), int(c)) for f, c in np.argwhere(despues.matriz & ~antes.matriz)}


def test_la_a_ocupa_solo_el_punto_1() -> None:
    vacia = _malla()
    dibujada = dibujar_claves(vacia, [ClaveGrafica("a", 20, 30)])
    assert _nuevos(vacia, dibujada.malla) == {(19, 30)} and dibujada.avisos == ()
    assert vacia.contar() == 0


def test_puntos_de_la_celda_y_dos_celdas() -> None:
    vacia = _malla()
    # y: puntos 1-3-4-5-6.
    una = dibujar_claves(vacia, [ClaveGrafica("y", 20, 30)]).malla
    assert _nuevos(vacia, una) == {(19, 30), (21, 30), (19, 31), (20, 31), (21, 31)}
    dos = dibujar_claves(vacia, [ClaveGrafica("ab", 20, 30)]).malla
    assert _nuevos(vacia, dos) == {(19, 28), (19, 31), (20, 31)}  # 3 columnas entre celdas


def test_zona_libre_respetada() -> None:
    # La celda va de la fila 19 a la 21: con un punto vacío en medio, cabe.
    justa = _malla((slice(17, 18), slice(0, 60)), (slice(23, 24), slice(0, 60)))
    assert _nuevos(justa, dibujar_claves(justa, [ClaveGrafica("a", 20, 30)]).malla) == {(19, 30)}
    tocando = _malla((slice(18, 19), slice(0, 60)))
    nuevos = _nuevos(tocando, dibujar_claves(tocando, [ClaveGrafica("a", 20, 30)]).malla)
    assert nuevos == {(20, 30)}  # baja una fila; está al lado y no necesita guía


def test_en_el_borde_de_la_malla() -> None:
    vacia = _malla()
    for fila, columna in ((0, 0), (vacia.filas - 1, vacia.columnas - 1)):
        dibujada = dibujar_claves(vacia, [ClaveGrafica("g", fila, columna)])
        assert dibujada.malla.contar() == 4 and not dibujada.avisos


def test_desplazada_con_guia() -> None:
    # Pasillo de cuatro filas: la clave sale por un extremo y la guía no cruza las líneas.
    pasillo = _malla((slice(18, 19), slice(25, 36)), (slice(23, 24), slice(25, 36)))
    dibujada = dibujar_claves(pasillo, [ClaveGrafica("g", 20, 30)])
    nuevos = _nuevos(pasillo, dibujada.malla)
    guia = sorted(p for p in nuevos if 25 <= p[1] <= 35)
    assert not dibujada.avisos and len(nuevos) == len(guia) + 4
    assert (20, 30) in guia and 1 < len(guia) <= PUNTOS_GUIA
    assert all(19 < fila < 22 for fila, _ in guia)
    columnas = [c for _, c in guia]
    assert all(abs(a - b) == 2 for a, b in zip(columnas, columnas[1:]))


def test_referencia_sobre_una_linea() -> None:
    linea = _malla((slice(20, 21), slice(0, 74)))
    dibujada = dibujar_claves(linea, [ClaveGrafica("g", 20, 30)])
    nuevos = _nuevos(linea, dibujada.malla)
    assert len(nuevos) == 4 and not dibujada.avisos
    assert all(abs(fila - 20) >= 2 for fila, _ in nuevos)


def test_la_desplazada_no_quita_el_sitio_a_otra() -> None:
    vacia = _malla()
    claves = [ClaveGrafica("a", 20, 30), ClaveGrafica("b", 20, 30), ClaveGrafica("c", 20, 34)]
    dibujada = dibujar_claves(vacia, claves)
    nuevos = _nuevos(vacia, dibujada.malla)
    assert {(19, 30), (19, 34), (19, 35)} <= nuevos and not dibujada.avisos
    assert len(nuevos) >= 5


@pytest.mark.parametrize(("distancia", "texto"), [(2.5, "La clave «a»"), (2.0, "El símbolo de la clave «a»")])
def test_sin_espacio_hay_aviso(distancia: float, texto: str) -> None:
    llena = _malla((slice(None), slice(None)), pagina=Pagina.desde_formato("A4", distancia_mm=distancia))
    dibujada = dibujar_claves(llena, [ClaveGrafica("a", 20, 30)])
    assert np.array_equal(dibujada.malla.matriz, llena.matriz)
    assert len(dibujada.avisos) == 1
    assert dibujada.avisos[0].startswith(f"{texto} no cabe cerca de la fila 21, columna 31")


def test_encerrada_no_cruza_el_contorno() -> None:
    # Recinto de 4 × 4 puntos libres: la clave solo cabe fuera y la guía cruzaría el contorno.
    cerrado = _malla((slice(18, 24), slice(28, 34)))
    for fila in range(19, 23):
        for columna in range(29, 33):
            cerrado.quitar(fila, columna)
    dibujada = dibujar_claves(cerrado, [ClaveGrafica("a", 20, 30)])
    assert len(dibujada.avisos) == 1 and dibujada.malla.contar() == cerrado.contar()


@pytest.mark.parametrize("distancia", [2.0, 1.6])
def test_rombo_en_las_otras_distancias(distancia: float) -> None:
    vacia = _malla(pagina=Pagina.desde_formato("A4", distancia_mm=distancia))
    malla = dibujar_claves(vacia, [ClaveGrafica("ab", 20, 30)]).malla
    assert np.array_equal(malla.matriz[19:22, 29:32], ROMBO) and malla.contar() == 4


# Proceso.
def _proceso() -> Proceso:
    proceso = Proceso(np.full((300, 200, 3), 255, np.uint8), PAGINA)
    proceso.poner_rotulos([Rotulo.crear("Río Ebro", Rectangulo(90, 140, 20, 20))])
    return proceso


def test_la_clave_esta_antes_de_la_edicion_manual() -> None:
    proceso = _proceso()
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    (punto,) = {(int(f), int(c)) for f, c in np.argwhere(resultado.conversion.malla.matriz)}
    centro = MallaPuntos(PAGINA).mm_a_punto(*proceso.encaje.a_mm(100, 150))
    assert abs(punto[0] + 1 - centro[0]) <= 1 and abs(punto[1] - centro[1]) <= 1
    assert resultado.malla.contar() == 1 and resultado.avisos_claves == ()
    proceso.edicion.borrar(*punto)
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert resultado.conversion.malla.contar() == 1 and resultado.malla.contar() == 0


def test_rotulo_fuera_de_la_imagen_y_rotulo_dibujado() -> None:
    proceso = _proceso()
    proceso.poner_rotulos([Rotulo.crear("x", Rectangulo(-90, 900, 20, 20))])
    assert proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro()).malla.contar() == 1
    proceso.poner_rotulos([])
    assert proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro()).malla.contar() == 0


def test_sin_liblouis_se_avisa(monkeypatch: pytest.MonkeyPatch) -> None:
    def fallar(*_argumentos: object) -> None:
        raise ErrorTraduccion("falta la biblioteca")

    monkeypatch.setattr(modulo_proceso, "dibujar_claves", fallar)
    resultado = _proceso().ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert avisos_resultado(resultado) == ["No se han dibujado las claves. falta la biblioteca"]


# Prueba física.
@pytest.mark.parametrize("papel", ["A4", "A3"])
def test_cli_prueba_claves(tmp_path: Path, papel: str) -> None:
    salida = tmp_path / "claves.ibe"
    assert main(["prueba-claves", "--papel", papel, "--salida", str(salida)]) == 0
    pagina = Pagina.desde_formato(papel, distancia_mm=2.5)
    trabajo = decodificar(salida.read_bytes())
    assert trabajo.distancia_mm == 2.5
    malla = trabajo.a_malla(pagina)
    assert np.array_equal(malla.matriz, prueba_claves(pagina).matriz)
    assert [c for c in range(malla.columnas) if malla.tiene(58, c)] == [26, 28, 30, 32, 34, 35]
    assert malla.tiene(78, 20) and not malla.matriz[77].any()
