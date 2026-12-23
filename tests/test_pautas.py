"""Pautas de las fichas: ejes vacíos, cuadrícula, puntos para unir y su paso por el archivo."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto, comprobar_documento
from imabraille.nucleo.fichas.composicion import componer, componer_microcapsulado
from imabraille.nucleo.fichas.formato import abrir_ficha, guardar_ficha
from imabraille.nucleo.fichas.modelo import (
    Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialIncrustado, Version,
)
from imabraille.nucleo.fichas.pautas import (
    FILAS_LIBRES, PASO_CUADRICULA, Pauta, TipoPauta, dibujar_pauta,
)
from imabraille.nucleo.funciones.definicion import DatosVentana
from imabraille.nucleo.legibilidad.origen import Clase
from imabraille.nucleo.microcapsulado import PaginaMixta
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
CUADRADO = Pauta(
    TipoPauta.UNIR, puntos=(("0", "0"), ("4", "0"), ("4", "4"), ("0", "4")), cerrada=True)


def _dibujar(pauta: Pauta, pagina: Pagina = PAGINA, solucionario: bool = False):
    lectura, hoja = dibujar_pauta(pauta, pagina, Tabla.ESPANOL, solucionario)
    comprobar_documento([hoja], pagina)
    return " ".join(lectura), hoja


def _ficha(pauta: Pauta, pagina: Pagina = PAGINA) -> Ficha:
    return Ficha(Cabecera("Ficha"), (Ejercicio("Dibuja.", pauta=pauta),), pagina)


def _lineas(hoja: PaginaGrafica) -> set[str]:
    return {e.nombre for e in hoja.origen.elementos if e.clase is Clase.LINEA}


@pytest.mark.parametrize("distancia", [1.6, 2.0, 2.5])
def test_cuadricula_con_su_separacion(distancia: float) -> None:
    pagina = replace(PAGINA, distancia_mm=distancia)
    lectura, hoja = _dibujar(Pauta(TipoPauta.CUADRICULA), pagina)
    filas, columnas = (np.unique(eje) for eje in np.nonzero(hoja.malla.matriz))
    assert set(np.diff(filas)) == set(np.diff(columnas)) == {PASO_CUADRICULA}
    assert hoja.malla.contar() == len(filas) * len(columnas)  # no falta ninguno
    assert filas[0] >= FILAS_LIBRES and columnas[0] < 4 and columnas[-1] >= hoja.malla.columnas - 4
    mm = f"{PASO_CUADRICULA * distancia:g}".replace(".", ",")
    assert f"cada {mm} mil" in lectura


def test_cuadricula_con_ejes_en_los_cruces() -> None:
    lectura, hoja = _dibujar(Pauta(TipoPauta.CUADRICULA, ejes=True))
    assert _lineas(hoja) == {"el eje x", "el eje y"} and "1 unidad mide 10" in lectura
    sueltos = [p for p, e in hoja.origen.puntos.items() if {x.clase for x in e} == {Clase.SIMBOLO}]
    ejes = {p for p, e in hoja.origen.puntos.items() if any(x.eje for x in e)}
    assert len(sueltos) > 100
    fila, columna = (np.bincount([p[n] for p in ejes]).argmax() for n in (0, 1))
    assert {(f - fila) % 4 for f, _ in sueltos} == {(c - columna) % 4 for _, c in sueltos} == {0}
    # Un punto vacío, al menos, entre la cuadrícula y los ejes.
    assert not any((f + i, c + j) in ejes for f, c in sueltos for i in (-1, 0, 1) for j in (-1, 0, 1))


def test_ejes_vacios() -> None:
    lectura, hoja = _dibujar(
        Pauta(TipoPauta.EJES, ventana=DatosVentana("-2", "8", "-3", "7", "1", "1")))
    assert _lineas(hoja) == {"el eje x", "el eje y"}
    assert "menos 2" in lectura and "8" in lectura and "Función" not in lectura
    with pytest.raises(ValueError, match="demasiado juntas"):
        _dibujar(Pauta(TipoPauta.EJES, ventana=DatosVentana("-50", "50", "-5", "5", "1", "1")))


@pytest.mark.parametrize("ejes", [False, True])
def test_puntos_para_unir_con_lineas_solo_en_el_solucionario(ejes: bool) -> None:
    pauta = replace(CUADRADO, ejes=ejes)
    lectura, alumno = _dibujar(pauta)
    _, solucion = _dibujar(pauta, solucionario=True)
    en_ejes = {"el eje x", "el eje y"} if ejes else set()
    assert _lineas(alumno) == en_ejes
    assert len(_lineas(solucion) - en_ejes) == 4
    assert solucion.malla.contar() > alumno.malla.contar() + 100
    for clase, cuantos in ((Clase.SIMBOLO, 4), (Clase.CLAVE, 4)):
        suyos = [
            {p for p, e in hoja.origen.puntos.items() if any(x.clase is clase for x in e)}
            for hoja in (alumno, solucion)]
        assert suyos[0] == suyos[1]  # puntos y números, en el mismo sitio
        elementos = {x for e in alumno.origen.puntos.values() for x in e if x.clase is clase}
        assert len(elementos) == cuantos
    assert "números" in lectura and "último con el primero" in lectura


def test_puntos_para_unir_sin_numeros_van_en_la_lista() -> None:
    lectura, hoja = _dibujar(CUADRADO, replace(PAGINA, distancia_mm=2.0))
    assert "2: x igual a 4, y igual a 0." in lectura and "números" not in lectura
    assert _lineas(hoja) == {"el eje x", "el eje y"}  # para poder leer las coordenadas
    assert not any(x.clase is Clase.CLAVE for x in hoja.origen.elementos)


def test_puntos_para_unir_demasiado_juntos() -> None:
    pauta = Pauta(TipoPauta.UNIR, puntos=(("0", "0"), ("0,1", "0"), ("50", "50")))
    with pytest.raises(ErrorFicha, match="1 y 2 quedan demasiado juntos"):
        _dibujar(pauta)


@pytest.mark.parametrize(("crear", "error"), [
    (lambda: Pauta(TipoPauta.UNIR, puntos=(("0", "0"),)), "al menos 2"),
    (lambda: replace(CUADRADO, puntos=CUADRADO.puntos[:2]), "al menos 3"),
    (lambda: replace(CUADRADO, puntos=(*CUADRADO.puntos, ("8/2", "0"))), "2 y 5 están"),
    (lambda: replace(CUADRADO, puntos=(("0", "x"), *CUADRADO.puntos)), "Punto 1"),
    (lambda: Ejercicio("a", MaterialIncrustado("m", b""), pauta=CUADRADO), "no los dos"),
])
def test_pautas_no_validas(crear, error: str) -> None:
    with pytest.raises(ErrorFicha, match=error):
        crear()


@pytest.mark.parametrize("distancia", [2.0, 2.5])
@pytest.mark.parametrize("pauta", [
    Pauta(TipoPauta.EJES), Pauta(TipoPauta.CUADRICULA), Pauta(TipoPauta.CUADRICULA, ejes=True),
    CUADRADO], ids=["ejes", "cuadricula", "cuadricula con ejes", "unir"])
def test_en_una_ficha(pauta: Pauta, distancia: float) -> None:
    pagina = replace(PAGINA, distancia_mm=distancia)
    ficha = _ficha(pauta, pagina)
    for version in Version:  # con el número del ejercicio en su hueco
        hojas = componer(ficha, version)
        comprobar_documento(hojas, pagina)
        assert [type(h) for h in hojas] == [PaginaTexto, PaginaGrafica]
    assert isinstance(componer_microcapsulado(ficha)[-1], PaginaMixta)


def test_ida_y_vuelta(tmp_path: Path) -> None:
    for pauta in (CUADRADO, Pauta(TipoPauta.EJES), Pauta(TipoPauta.CUADRICULA, ejes=True)):
        guardar_ficha(_ficha(pauta), tmp_path / "f.imaficha")
        assert abrir_ficha(tmp_path / "f.imaficha") == _ficha(pauta)
