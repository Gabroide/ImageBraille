"""Texto con fórmulas: tramos, maquetación, notación de los informes, fichas y prueba."""

from pathlib import Path

import pytest
from sympy import Rational, pi, sqrt

from imabraille.__main__ import main
from imabraille.gui.panel_texto import linea_en
from imabraille.i18n import CASTELLANO
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.prueba_cmu import FORMULAS
from imabraille.nucleo.braille import matematicas, texto_matematico
from imabraille.nucleo.braille.celdas import MATEMATICA, a_unicode, desde_unicode
from imabraille.nucleo.braille.maquetacion import GUION, Bloque, maquetar
from imabraille.nucleo.braille.matematicas import CARPETA, ErrorMatematicas, MotorCMU
from imabraille.nucleo.braille.numeracion import numerar
from imabraille.nucleo.braille.retraduccion import retraducir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import (
    ErrorFormula, Formula, a_bloque, en_tinta, incrustar, lleva_formulas, marcar, separar,
)
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.braille.tratamiento import linea_matematica, texto_a_paginas
from imabraille.nucleo.fichas.composicion import componer as componer_ficha
from imabraille.nucleo.fichas.errores import ErrorFicha
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.fichas.variantes import Variante
from imabraille.nucleo.funciones import notacion
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.formula import decimal_escrito, funcion_escrita, valor_escrito
from imabraille.nucleo.funciones.grafica import OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Limite, Tramo
from imabraille.nucleo.funciones.numeros import valor_exacto
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.ventana import ventana_automatica
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.pantallas.exportar import _braille

con_mathcat = pytest.mark.skipif(
    not (CARPETA / f"{matematicas.MODULO}.pyd").is_file(), reason="falta vendor/mathcat")
PAGINA = Pagina.desde_formato("A4")
ES = Tabla.ESPANOL


def _texto(texto: str) -> str:
    return a_unicode(Traductor().a_braille(texto, ES))


def _latex(latex: str) -> str:
    return a_unicode(MotorCMU().latex_a_braille(latex)).rstrip("⠀")


def _lineas(texto: str, ancho: int = 30) -> list[str]:
    return [a_unicode(x) for hoja in texto_a_paginas(texto, ES, ancho, 25) for x in hoja.lineas]


@pytest.fixture
def sin_motor(monkeypatch: pytest.MonkeyPatch) -> None:
    def falta() -> None:
        raise ErrorMatematicas("Falta la biblioteca.")

    monkeypatch.setattr(texto_matematico, "MotorCMU", falta)
    monkeypatch.setattr(notacion, "motor_disponible", lambda: False)


# Tramos.
@pytest.mark.parametrize(("texto", "tramos"), [
    ("sin nada", ["sin nada"]), ("", []),
    ("Sea $x^2$, y", ["Sea ", Formula("x^2", "$x^2$"), ", y"]),
    ("Vale $x$", ["Vale ", Formula("x", "$x$")]),  # al final de la línea
    ("$a$\n$b$", [Formula("a", "$a$"), "\n", Formula("b", "$b$")]),
    ("$a$$b$", [Formula("a", "$a$"), Formula("b", "$b$")]),
    (r"cuesta 5\$ o $5\%$", ["cuesta 5$ o ", Formula(r"5\%", r"$5\%$")]),
    (r"$3\$$ y 2\$", [Formula(r"3\$", r"$3\$$"), " y 2$"]),
])
def test_separar(texto: str, tramos: list) -> None:
    assert separar(texto) == tramos


@pytest.mark.parametrize("texto", ["cuesta 5$", "$a$ y $b", "$a\nb$"])
def test_un_dolar_sin_pareja_es_un_error(texto: str) -> None:
    with pytest.raises(ErrorFormula, match="sin pareja"):
        separar(texto)


def test_incrustada_vuelve_a_tinta() -> None:
    marcado = marcar(r"Sea $x$, de 2\$")
    assert lleva_formulas(marcado) and not lleva_formulas("Sea x")
    assert en_tinta(marcado) == "Sea $x$, de 2$"


# Unión con el texto y maquetación.
@con_mathcat
def test_cada_tramo_con_su_motor() -> None:
    assert _lineas("Sea $x^2$, y")[0] == "⠀⠀" + _texto("Sea ") + _latex("x^2") + _texto(", y")
    assert _lineas(r"son 5\$")[0] == "⠀⠀" + _texto("son 5$")


@con_mathcat
def test_blanco_final_solo_ante_otro_signo() -> None:
    """«1/2,» sin el blanco se leería 1/21; ante un espacio, sobra."""
    assert _lineas(r"$\frac{1}{2}$, y")[0] == "⠀⠀⠼⠁⠆⠀⠂⠀⠽"
    assert _lineas(r"$\frac{1}{2}$ y")[0] == "⠀⠀⠼⠁⠆⠀⠽"


@con_mathcat
def test_una_formula_que_cabe_no_se_parte() -> None:
    formula = _latex("(2;5)")  # tiene un blanco
    assert "⠀" in formula
    assert _lineas("palabras $(2;5)$ fin", 14) == ["⠀⠀" + _texto("palabras"), formula + _texto(" fin")]


@con_mathcat
def test_una_formula_larga_se_parte_tras_un_operador() -> None:
    latex = "+".join(["x^2"] * 9)
    lineas = _lineas(f"${latex}$", 20)
    assert len(lineas) > 1 and all(len(linea) <= 20 for linea in lineas)
    assert all(linea.endswith("⠖") for linea in lineas[:-1])
    assert "".join(lineas).lstrip("⠀") == _latex(latex)


@con_mathcat
def test_no_se_parte_por_una_fraccion_ni_por_un_menos_de_signo() -> None:
    latex = r"abc\frac{1}{6}+x^{-2}"
    assert _lineas(f"${latex}$", 12) == ["⠀⠀⠁⠃⠉⠼⠁⠖⠀⠖", "⠭⠡⠤⠼⠃"]


def test_sin_operadores_se_parte_sin_guion() -> None:
    celdas = [m | MATEMATICA for m in desde_unicode("⠭" * 12)]
    hoja, = maquetar([Bloque(celdas)], 8, 5)
    assert [len(linea) for linea in hoja.lineas] == [8, 6] and GUION not in hoja.lineas[0]
    assert _braille(celdas) == "⠭" * 12


@con_mathcat
def test_formula_y_tinta_van_en_la_misma_linea() -> None:
    hoja, = texto_a_paginas(r"uno $\frac{a}{b} + 1$ dos tres", ES, 14, 25)
    assert hoja.tinta[0].split() == ["uno", *r"$\frac{a}{b} + 1$".split()]
    assert hoja.tinta[1] == "dos tres"


@con_mathcat
def test_numerar_y_retraducir_conservan_las_formulas() -> None:
    paginas = texto_a_paginas("Sea $x^2$ el área", ES, 30, 25)
    assert _latex("x^2") in a_unicode(numerar(paginas, 30, 25)[0].lineas[0])
    catalan, = retraducir(paginas, Tabla.CATALAN, 30, 25)
    assert _latex("x^2") in a_unicode(catalan.lineas[0])
    assert catalan.lineas != paginas[0].lineas


@con_mathcat
def test_error_con_su_linea() -> None:
    with pytest.raises(ErrorFormula, match=r"Línea 2: .*noexiste"):
        texto_a_paginas("bien\nmal $\\noexiste$", ES, 30, 25)


# Modo matemático.
@con_mathcat
@pytest.mark.parametrize("linea", ["x^2", " $x^2$ "])
def test_modo_matematico(linea: str) -> None:
    assert "".join(map(a_unicode, linea_matematica(linea, ES, 30))).strip("⠀") == _latex("x^2")


def test_linea_del_cursor() -> None:
    texto = "uno\n\ntres"
    assert [linea_en(texto, n) for n in (0, 3, 5, 7, 11)] == ["uno", "uno", "", "tres", "tres"]


# Notación de los informes.
def _paginas(texto: str) -> str:
    funcion = Funcion((Tramo(interpretar(texto)),))
    grafica, estudio = Grafica.de(funcion), estudiar(funcion)
    opciones = OpcionesGrafica()
    ventana = ventana_automatica(grafica, [estudio], PAGINA)
    dibujo = dibujar(grafica, [estudio], ventana, opciones, PAGINA)
    paginas = componer([estudio], dibujo, opciones, ES)[:-1]
    return "\n".join(a_unicode(linea) for hoja in paginas for linea in hoja.lineas)


@con_mathcat
def test_el_informe_usa_cmu() -> None:
    escrito = _paginas("x^3-3x")
    assert _latex("f(x)=x^3-3x") in escrito and _latex(r"\sqrt{3}") in escrito
    assert _texto("al cubo") not in escrito


def test_el_informe_va_con_palabras_sin_motor(sin_motor: None) -> None:
    escrito = _paginas("x^3-3x")
    assert _texto("al cubo") in escrito and "⠡" not in escrito


@con_mathcat
def test_tramo_con_su_condicion() -> None:
    funcion = Funcion((Tramo(
        interpretar("x^2"), Limite(interpretar("-1"), True), Limite(interpretar("2"), False)),))
    bloque = a_bloque(funcion_escrita(funcion, Escritura.CMU, CASTELLANO), ES)
    assert a_unicode(m & 63 for m in bloque.mascaras) == (
        _latex("f(x)=x^2") + _texto(", si ") + _latex(r"-1\leq x<2"))


@con_mathcat
@pytest.mark.parametrize(("valor", "latex", "detras"), [
    (Rational(3, 4), r"\frac{3}{4}", " (0,75)"),
    (sqrt(3), r"\sqrt{3}", " (aproximadamente 1,732)"), (3 * pi, r"3\pi", None),
])
def test_valores_en_cmu(valor: object, latex: str, detras: str | None) -> None:
    escrito = valor_escrito(valor_exacto(valor), CASTELLANO, Escritura.CMU)
    braille = a_unicode(m & 63 for m in a_bloque(escrito, ES).mascaras)
    assert braille.startswith(_latex(latex)) and lleva_formulas(escrito)
    assert detras is None or braille.endswith(_texto(detras))


def test_enteros_y_decimales_no_cambian() -> None:
    assert valor_escrito(valor_exacto(Rational(-2)), CASTELLANO, Escritura.CMU) == "menos 2"
    assert decimal_escrito(-1.5, CASTELLANO, Escritura.CMU) == "menos 1,5"
    assert en_tinta(decimal_escrito(1.5e15, CASTELLANO, Escritura.CMU)) == "1,5·10^15"


def test_respaldo_con_palabras_y_aviso(sin_motor: None) -> None:
    avisos: list[str] = []
    marcado = incrustar(Formula("<math/>", "x²", "x al cuadrado"))
    bloque = a_bloque(f"{marcado} y {marcado}", ES, avisos=avisos)
    assert bloque.texto == "x al cuadrado y x al cuadrado"
    assert len(avisos) == 1 and "Falta la biblioteca" in avisos[0]
    with pytest.raises(ErrorFormula, match="Falta la biblioteca"):
        a_bloque(marcar("$x$"), ES)


# Fichas.
def _ficha(ejercicio: Ejercicio) -> Ficha:
    return Ficha(Cabecera("Ficha"), (ejercicio,), PAGINA, ES)


@con_mathcat
def test_enunciado_con_formula() -> None:
    hoja, = componer_ficha(_ficha(Ejercicio("Resuelve $x^2=4$.")))
    assert any(_latex("x^2=4") + "⠄" in a_unicode(linea) for linea in hoja.lineas)


@pytest.mark.parametrize("enunciado", ["Cuesta 5$", "Halla $\\frac{1$"])
def test_enunciado_con_error_dice_su_ejercicio(enunciado: str) -> None:
    with pytest.raises(ErrorFicha, match="Ejercicio 1: "):
        componer_ficha(_ficha(Ejercicio(enunciado)))


def test_una_variante_conserva_las_llaves_de_la_formula() -> None:
    variante = Variante(None, {"a": "12", "b": "-5"})
    assert variante.poner(r"{a} y $\frac{a}{b}+{c}$, {b}") == r"12 y $\frac{12}{-5}+{c}$, -5"


# Prueba física.
@con_mathcat
def test_orden_prueba_cmu(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ruta = tmp_path / "cmu.ibe"
    assert main(["prueba-cmu", "--salida", str(ruta)]) == 0
    paginas = decodificar(ruta.read_bytes()).a_paginas(PAGINA)
    assert len(FORMULAS) == 20 and len(paginas) >= 2
    assert any(_latex(r"A=\pi r^2") in a_unicode(linea) for linea in paginas[0].lineas)
    assert "20. x=" in capsys.readouterr().out
