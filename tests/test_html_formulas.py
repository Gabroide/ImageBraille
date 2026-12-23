"""Fórmulas MathML de un documento HTML: lectura, braille y proyecto."""

from pathlib import Path

import pytest

from imabraille.gui.panel_documento import texto_bloque
from imabraille.nucleo.braille import matematicas, texto_matematico
from imabraille.nucleo.braille.celdas import a_unicode
from imabraille.nucleo.braille.matematicas import CARPETA, ErrorMatematicas, MotorCMU
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import en_tinta
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.conversion_documento import ConversorDocumento, EstadoDocumento
from imabraille.nucleo.lectura.carga import cargar
from imabraille.nucleo.lectura.modelo import Documento, Elemento_lista, Parrafo, Titulo
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import ProyectoDocumento, abrir_proyecto, guardar_proyecto

con_mathcat = pytest.mark.skipif(
    not (CARPETA / f"{matematicas.MODULO}.pyd").is_file(), reason="falta vendor/mathcat")
PAGINA = Pagina.desde_formato("A4")
ES = Tabla.ESPANOL


def _texto(texto: str) -> str:
    return a_unicode(Traductor().a_braille(texto, ES))


def _latex(latex: str) -> str:
    return a_unicode(MotorCMU().latex_a_braille(latex)).rstrip("⠀")


HTML = """<h1>Raíz <math><msqrt><mn>2</mn></msqrt></math></h1>
<p>Sea <math alttext="x^2"><semantics><mrow><msup><mi>x</mi><mn>2</mn></msup></mrow>
<annotation encoding="application/x-tex">x^2</annotation></semantics></math>, y
<mml:math onclick="a()"><mml:mi>a</mml:mi><mml:mo>&lt;</mml:mo><mml:mi>b</mml:mi></mml:math>.</p>
<ul><li>Cuesta 5$ o 6$</li></ul><p>x <math></math> fin <math><mi>c</p>"""


def _documento(carpeta: Path, html: str = HTML) -> Documento:
    ruta = carpeta / "a.html"
    ruta.write_text(html, encoding="utf-8")
    return cargar(ruta)


def test_html_con_formulas(tmp_path: Path) -> None:
    documento = _documento(tmp_path)
    titulo, parrafo, elemento, ultimo = documento.bloques
    assert isinstance(titulo, Titulo) and documento.titulo == "Raíz 2"
    assert isinstance(parrafo, Parrafo) and en_tinta(parrafo.texto) == "Sea x^2, y a < b."
    assert "annotation" not in parrafo.texto and "a&lt;" not in parrafo.texto
    assert "&lt;" in parrafo.texto
    assert elemento == Elemento_lista(1, "Cuesta 5$ o 6$")  # en un documento el dólar es un dólar
    assert en_tinta(ultimo.texto) == "x fin c"
    assert texto_bloque(parrafo) == "Párrafo: Sea x^2, y a < b."


@con_mathcat
def test_html_a_braille(tmp_path: Path) -> None:
    documento = _documento(tmp_path)
    estado = EstadoDocumento.inicial(documento, "a", PAGINA)
    resultado = ConversorDocumento(documento).convertir(estado)
    escrito = "\n".join(a_unicode(linea) for linea in resultado.paginas[0].lineas)
    assert _texto("Sea ") + _latex("x^2") + _texto(", y ") + _latex("a<b") + _texto(".") in escrito
    assert not resultado.avisos


def test_html_sin_motor_avisa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def falta() -> None:
        raise ErrorMatematicas("Falta la biblioteca.")

    monkeypatch.setattr(texto_matematico, "MotorCMU", falta)
    documento = _documento(tmp_path)
    estado = EstadoDocumento.inicial(documento, "a", PAGINA)
    avisos = ConversorDocumento(documento).convertir(estado).avisos
    assert any("«x^2»" in aviso for aviso in avisos)


def test_proyecto_con_formulas(tmp_path: Path) -> None:
    documento = _documento(tmp_path)
    proyecto = ProyectoDocumento(
        b"html", documento, EstadoDocumento.inicial(documento, "a", PAGINA))
    guardar_proyecto(proyecto, tmp_path / "a.imabraille")
    assert abrir_proyecto(tmp_path / "a.imabraille") == proyecto
