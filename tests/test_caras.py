"""Doble cara y numeración: reparto en hojas, número sin pisar texto, trabajos y prueba física."""

import json
from pathlib import Path

import numpy as np
import pytest

from imabraille.__main__ import main
from imabraille.impresion.decodificador import TrabajoNoValido, decodificar
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.index_v5 import cabecera, generar_trabajos
from imabraille.nucleo.braille.maquetacion import Bloque, maquetar
from imabraille.nucleo.braille.numeracion import (
    ANCHO_MINIMO_NUMERADA,
    CELDAS_LIBRES,
    celdas_numero,
    numerar,
)
from imabraille.nucleo.braille.traductor import CARPETA
from imabraille.nucleo.caras import Reparto, repartir
from imabraille.nucleo.configuracion import Configuracion, cargar_configuracion, guardar_configuracion
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")
ANCHO, ALTO = PAGINA.caracteres_por_linea, PAGINA.lineas_por_pagina


def _paginas(tipos: str) -> list[PaginaBraille]:
    """«TG»: una página de texto y una gráfica. Cada texto es distinto."""
    return [
        PaginaTexto(((n,),)) if tipo == "T" else PaginaGrafica(MallaPuntos(PAGINA))
        for n, tipo in enumerate(tipos, 1)]


def _tipos(paginas) -> str:
    """Al revés, con «-» en las páginas vacías."""
    return "".join(
        "G" if not isinstance(p, PaginaTexto) else "T" if p.lineas else "-" for p in paginas)


def _repartir(tipos: str) -> Reparto:
    return repartir([_paginas(tipos)], doble_cara=True)


# Reparto.
@pytest.mark.parametrize(("tipos", "caras", "hojas", "vacias"), [
    ("TG", "T-G", 2, 1),
    ("TTG", "TTG", 2, 0),
    ("TTTGTT", "TTT-G-TT", 4, 2),
    ("GGT", "G-G-T", 3, 2),
    ("TTT", "TTT", 2, 0),
    ("GG", "GG", 2, 0),  # sin texto no hay doble cara
])
def test_ninguna_grafica_en_un_reverso(tipos: str, caras: str, hojas: int, vacias: int) -> None:
    reparto = _repartir(tipos)
    assert _tipos(reparto.caras) == caras
    assert reparto.doble_cara is ("T" in tipos)
    assert _tipos(reparto.paginas) == tipos
    assert reparto.resumen() == (
        f"Hojas: {hojas}. Caras impresas: {len(tipos)}. Páginas en blanco añadidas: {vacias}.")


def test_a_una_cara_no_se_anade_nada() -> None:
    reparto = repartir([_paginas("TGT")], doble_cara=False)
    assert _tipos(reparto.caras) == "TGT" and len(reparto.hojas) == 3 and not reparto.vacias


def test_cada_documento_empieza_en_una_hoja() -> None:
    reparto = repartir([_paginas("TTT"), _paginas("TT")], doble_cara=True)
    assert _tipos(reparto.caras) == "TTT-TT"
    trabajo, = generar_trabajos(reparto, PAGINA)
    assert _tipos(decodificar(trabajo).a_paginas(PAGINA)) == "TTT-TT"


# Trabajos.
def test_trabajos_separados() -> None:
    trabajos = [decodificar(datos) for datos in generar_trabajos(_repartir("TTTGGT"), PAGINA)]
    assert [_tipos(t.a_paginas(PAGINA)) for t in trabajos] == ["TTT", "GG", "T"]
    assert [t.doble_cara for t in trabajos] == [True, False, False]


def test_cabecera_con_dp2() -> None:
    assert b",DP2," in cabecera(PAGINA, 1, 1, doble_cara=True)
    assert b",DP1," in cabecera(PAGINA, 1, 1)
    reparto = _repartir("TTTGTT")
    datos = exportar(reparto.caras, PAGINA, Formato.IBE, doble_cara=True)
    trabajo = decodificar(datos)
    assert trabajo.doble_cara and _tipos(trabajo.a_paginas(PAGINA)) == "TTT-G-TT"
    with pytest.raises(TrabajoNoValido, match="DP6"):
        decodificar(datos.replace(b"DP2", b"DP6"))


# Numeración.
def test_celdas_del_numero() -> None:
    assert celdas_numero(120) == (0x3C, 0x01, 0x03, 0x1A)


def _comprobar_numeros(paginas, ancho: int, alto: int) -> None:
    for numero, hoja in enumerate(paginas, 1):
        if isinstance(hoja, PaginaGrafica):
            continue
        celdas = celdas_numero(numero)
        linea = hoja.lineas[0]
        assert len(linea) == ancho and linea[-len(celdas):] == celdas
        assert not any(linea[-len(celdas) - CELDAS_LIBRES:-len(celdas)])
        assert len(hoja.lineas) <= alto and all(len(x) <= ancho for x in hoja.lineas)


def _texto_sin_numeros(paginas) -> list[int]:
    """Las celdas escritas, en orden, sin los números de página."""
    celdas = []
    for numero, hoja in enumerate(paginas, 1):
        primera, *resto = hoja.lineas
        celdas += [*primera[:-len(celdas_numero(numero))], *(c for linea in resto for c in linea)]
    return [c for c in celdas if c]


@pytest.mark.parametrize("semilla", range(5))
def test_la_numeracion_no_pisa_el_texto(semilla: int) -> None:
    azar = np.random.default_rng(semilla)
    bloques = [
        Bloque([c for _ in range(azar.integers(1, 60))
                for c in (*azar.integers(1, 36, azar.integers(1, 9)).tolist(), 0)])
        for _ in range(40)]
    originales = maquetar(bloques, 20, 10)
    numeradas = numerar(originales, 20, 10)
    _comprobar_numeros(numeradas, 20, 10)
    assert len(numeradas) >= len(originales) > 10
    sin_numeros = [c for p in originales for linea in p.lineas for c in linea if c]
    assert _texto_sin_numeros(numeradas) == sin_numeros


def test_la_grafica_cuenta_pero_no_lleva_numero() -> None:
    texto = maquetar([Bloque([1] * 5)], ANCHO, ALTO)
    grafica = _paginas("G")[0]
    paginas = numerar([*texto, grafica, *maquetar([Bloque([3] * 5)], ANCHO, ALTO)], ANCHO, ALTO)
    assert _tipos(paginas) == "TGT" and paginas[1] is grafica
    _comprobar_numeros(paginas, ANCHO, ALTO)


def test_el_braille_escrito_a_mano_conserva_sus_lineas() -> None:
    llena = PaginaTexto(tuple((n,) * 20 for n in range(1, 11)))
    corta = PaginaTexto(((40,), (41,)))
    numeradas = numerar([llena, corta], 20, 10)
    _comprobar_numeros(numeradas, 20, 10)
    assert numeradas[0].lineas[1:] == llena.lineas[:9]
    # La línea que no cupo pasa a la segunda página y obliga a bajar el resto.
    assert numeradas[1].lineas[1:] == (llena.lineas[9], *corta.lineas)
    sola, = numerar([corta], 20, 10)
    assert sola.lineas[0][0] == 40 and sola.lineas[1:] == corta.lineas[1:]


def test_papel_demasiado_estrecho() -> None:
    with pytest.raises(ValueError, match="numerar"):
        numerar(_paginas("T"), ANCHO_MINIMO_NUMERADA - 1, 10)


def test_configuracion_anterior_sin_estas_opciones(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    guardar_configuracion(Configuracion(celdas_linea=20), ruta)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    del datos["configuracion"]["impresion"]["doble_cara"]
    del datos["configuracion"]["impresion"]["numerar"]
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion(celdas_linea=20)


# Orden.
@pytest.mark.skipif(not (CARPETA / "liblouis.dll").is_file(), reason="falta la DLL de liblouis")
def test_cli_prueba_doble_cara(tmp_path: Path) -> None:
    salida = tmp_path / "doble.ibe"
    assert main(["prueba-doble-cara", "--salida", str(salida)]) == 0
    trabajo = decodificar(salida.read_bytes())
    caras = trabajo.a_paginas(PAGINA)
    assert trabajo.doble_cara and _tipos(caras) == "TTT-G-TT"
    _comprobar_numeros([c for c in caras if _tipos([c]) != "-"], ANCHO, ALTO)
    assert all(len(c.lineas) == ALTO for c in caras if _tipos([c]) == "T")
