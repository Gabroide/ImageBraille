"""Traducción con liblouis. Los que necesitan la DLL se omiten si no está."""

from pathlib import Path

import pytest

from imabraille.nucleo.braille.celdas import a_unicode
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import CARPETA, ErrorTraduccion, Traductor

con_dll = pytest.mark.skipif(
    not (CARPETA / "liblouis.dll").is_file(), reason="falta vendor/liblouis/liblouis.dll"
)


def _braille(texto: str, tabla: Tabla) -> str:
    return a_unicode(Traductor().a_braille(texto, tabla))


def test_sin_dll_explica_la_solucion(tmp_path: Path) -> None:
    with pytest.raises(ErrorTraduccion, match="Vuelva a instalar"):
        Traductor(tmp_path)


@con_dll
def test_la_dll_se_carga_una_vez() -> None:
    assert Traductor()._liblouis is Traductor()._liblouis


@con_dll
def test_existen_todas_las_tablas() -> None:
    for tabla in Tabla:
        assert (CARPETA / "tables" / tabla.archivo).is_file()


@con_dll
@pytest.mark.parametrize(("texto", "braille"), [
    ("hola", "⠓⠕⠇⠁"), ("Hola", "⠨⠓⠕⠇⠁"), ("HOLA", "⠨⠨⠓⠕⠇⠁"), ("2026", "⠼⠃⠚⠃⠋"),
    ("ñ", "⠻"), ("á", "⠷"), ("ü", "⠳"),
])
def test_espanol(texto: str, braille: str) -> None:
    assert _braille(texto, Tabla.ESPANOL) == braille


@con_dll
@pytest.mark.parametrize(("texto", "braille"), [("ç", "⠯"), ("l·l", "⠇⠐⠇"), ("à", "⠷")])
def test_catalan(texto: str, braille: str) -> None:
    assert _braille(texto, Tabla.CATALAN) == braille


@con_dll
def test_contraido_es_mas_corto() -> None:
    texto = "Para que los niños puedan leer."
    assert len(_braille(texto, Tabla.ESPANOL_CONTRAIDO)) < len(_braille(texto, Tabla.ESPANOL))


@con_dll
def test_respeta_los_saltos_de_linea() -> None:
    traductor = Traductor()
    mascaras = traductor.a_braille("a\r\n\nb\n", Tabla.ESPANOL)
    assert a_unicode(mascaras) == "⠁\n\n⠃\n"
    assert traductor.a_texto(mascaras, Tabla.ESPANOL) == "a\n\nb\n"


@con_dll
def test_texto_largo_no_se_corta() -> None:
    traductor = Traductor()
    texto = "El niño come pan. " * 2000
    assert traductor.a_texto(traductor.a_braille(texto, Tabla.ESPANOL), Tabla.ESPANOL) == texto


@con_dll
def test_caracter_desconocido_sale_como_codigo_de_6_puntos() -> None:
    assert _braille("a😀b", Tabla.ESPANOL) == "⠁⠄⠳⠽⠁⠋⠋⠚⠚⠄⠃"


@con_dll
def test_tabla_que_falta_da_error_claro(tmp_path: Path) -> None:
    (tmp_path / "liblouis.dll").write_bytes((CARPETA / "liblouis.dll").read_bytes())
    with pytest.raises(ErrorTraduccion, match="es-g1.ctb"):
        Traductor(tmp_path).a_braille("hola", Tabla.ESPANOL)


# Frase y lo que devuelve la retrotraducción si no es la misma frase.
# Limitaciones de liblouis 3.40.0:
# - Catalán: «l·l» vuelve con el carácter «ŀ», y el punto y la interrogación finales
#   vuelven como «'» y «5», porque comparten celda con ellos.
# - Contraído: muchas celdas son a la vez letra, contracción y signo (número e «ion»).
VUELTAS = [
    (Tabla.ESPANOL, "El niño come pan.", None),
    (Tabla.ESPANOL, "¿Dónde está la estación?", None),
    (Tabla.ESPANOL, "Tengo 25 años y 3 hijos.", None),
    (Tabla.ESPANOL, "La cigüeña voló sobre Málaga.", None),
    (Tabla.ESPANOL, "Compró pan, leche y queso; después volvió.", None),
    (Tabla.CATALAN, "El nen menja pa.", "El nen menja pa'"),
    (Tabla.CATALAN, "La col·lecció és nova.", "La coŀlecció és nova'"),
    (Tabla.CATALAN, "Què vols fer avui?", "Què vols fer avui5"),
    (Tabla.CATALAN, "Tinc 25 anys i 3 fills.", "Tinc 25 anys i 3 fills'"),
    (Tabla.CATALAN, "Açò és una plaça, oi?", "Açò és una plaça, oi5"),
    (Tabla.ESPANOL_CONTRAIDO, "Para que los niños puedan leer.", None),
    (Tabla.ESPANOL_CONTRAIDO, "El niño come pan.", None),
    (Tabla.ESPANOL_CONTRAIDO, "Tengo 25 años y 3 hijos.", "Tengo ionbe años y ioncia hjos."),
    (Tabla.ESPANOL_CONTRAIDO, "La cigüeña voló sobre Málaga.", "La cigueeña voló sobre Málaga."),
    (Tabla.ESPANOL_CONTRAIDO, "Compró pan, leche y queso; después volvió.",
     "-pró panab leche y quesobre después volvió."),
]


@con_dll
@pytest.mark.parametrize(("tabla", "frase", "vuelta"), VUELTAS)
def test_retrotraduccion(tabla: Tabla, frase: str, vuelta: str | None) -> None:
    traductor = Traductor()
    assert traductor.a_texto(traductor.a_braille(frase, tabla), tabla) == (vuelta or frase)
