"""Tablas de euskera y gallego, tablas propias e idioma del OCR. Etapa 44."""

from pathlib import Path

import pytest

from imabraille.nucleo.braille.celdas import a_unicode
from imabraille.nucleo.braille.tablas import (
    IGUAL_QUE_TABLA,
    Tabla,
    contenido_de,
    elegir_contenidos,
    tabla_de_idioma,
)
from imabraille.nucleo.braille.traductor import CARPETA, Traductor
from imabraille.nucleo.rotulos.ocr import idioma_ocr

con_dll = pytest.mark.skipif(
    not (CARPETA / "liblouis.dll").is_file(), reason="falta vendor/liblouis/liblouis.dll"
)
PALABRAS = {
    Tabla.EUSKERA: ["txakurra", "hitzaldi", "ñabardura"],
    Tabla.GALLEGO: ["xeografía", "ningunha", "aínda"],
}


@con_dll
@pytest.mark.parametrize("tabla", list(PALABRAS))
def test_ida_y_vuelta_como_la_espanola(tabla: Tabla) -> None:
    traductor = Traductor()
    for palabra in PALABRAS[tabla]:
        mascaras = traductor.a_braille(palabra, tabla)
        assert mascaras == traductor.a_braille(palabra, Tabla.ESPANOL)
        assert traductor.a_texto(mascaras, tabla) == palabra
    assert a_unicode(traductor.a_braille("ñabardura", Tabla.EUSKERA))[0] == "⠻"


@con_dll
def test_la_tabla_propia_se_carga_si_existe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    traductor = Traductor()
    espanola = (CARPETA / "tables" / "es-g1.ctb").as_posix()
    (tmp_path / "imabraille-eu.ctb").write_text(
        f"include {espanola}\nalways tx 123456\n", encoding="utf-8")
    monkeypatch.setattr(traductor._liblouis, "_tablas", tmp_path)
    assert traductor.a_braille("txakurra", Tabla.EUSKERA)[0] == 0x3F
    # En la carpeta de liblouis no hay tabla propia: vuelve a `eu.tbl`.
    monkeypatch.undo()
    assert traductor.a_braille("txakurra", Tabla.EUSKERA)[0] != 0x3F


def test_igual_que_la_tabla_elige_su_catalogo() -> None:
    elegir_contenidos(IGUAL_QUE_TABLA)
    assert contenido_de(Tabla.EUSKERA).idioma == "eu"
    assert contenido_de(Tabla.GALLEGO).idioma == "gl"
    elegir_contenidos("ca")
    try:
        assert contenido_de(Tabla.GALLEGO).idioma == "ca"
    finally:
        elegir_contenidos(IGUAL_QUE_TABLA)


def test_tabla_de_idioma() -> None:
    assert tabla_de_idioma("eu-ES") is Tabla.EUSKERA
    assert tabla_de_idioma("gl") is Tabla.GALLEGO
    assert tabla_de_idioma("ca-ES") is Tabla.CATALAN
    assert tabla_de_idioma("es-ES") is Tabla.ESPANOL
    assert tabla_de_idioma("fr-FR") is Tabla.ESPANOL


@pytest.mark.parametrize("idioma", ["es", "ca", "eu", "gl"])
def test_idioma_ocr_instalado(idioma: str) -> None:
    instalados = {f"{codigo}-ES": codigo for codigo in ("es", "ca", "eu", "gl")}
    assert idioma_ocr(idioma, instalados) == (f"{idioma}-ES", None)


def test_idioma_ocr_sin_instalar_usa_castellano_con_aviso() -> None:
    elegido, aviso = idioma_ocr("eu", {"es-ES": "Español", "en-US": "English"})
    assert elegido == "es-ES"
    assert aviso is not None and "«eu»" in aviso and "castellano" in aviso
    elegido, aviso = idioma_ocr("gl", {})
    assert elegido == "es" and aviso is not None
