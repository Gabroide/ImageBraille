"""Fórmulas en CMU con MathCAT. Los que necesitan la biblioteca se omiten si no está."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sympy import Float, Rational, log, pi, sin, sqrt

from imabraille.nucleo.braille import matematicas
from imabraille.nucleo.braille.celdas import a_unicode, desde_unicode
from imabraille.nucleo.braille.matematicas import (
    CARPETA, ErrorMatematicas, MotorCMU,
)
from imabraille.nucleo.funciones.operaciones import X, raiz

REFERENCIA = Path(__file__).parent / "datos" / "cmu_referencia.json"
FORMULAS = ("x^2", r"\frac{1}{2}", r"\sqrt{x}", "|x|", "3,5", r"\pi")

con_mathcat = pytest.mark.skipif(
    not (CARPETA / f"{matematicas.MODULO}.pyd").is_file(), reason="falta vendor/mathcat"
)


@con_mathcat
@pytest.mark.parametrize("latex", FORMULAS)
def test_la_salida_son_celdas_de_6_puntos(latex: str) -> None:
    mascaras = MotorCMU().latex_a_braille(latex)
    assert mascaras and all(0 <= mascara < 64 for mascara in mascaras)
    assert desde_unicode(a_unicode(mascaras)) == mascaras


@con_mathcat
def test_coincide_con_la_referencia() -> None:
    """La primera vez la guarda. Para aceptar un cambio de MathCAT, se borra el archivo."""
    actual = {latex: a_unicode(MotorCMU().latex_a_braille(latex)) for latex in FORMULAS}
    if not REFERENCIA.is_file():
        REFERENCIA.parent.mkdir(exist_ok=True)
        REFERENCIA.write_text(
            json.dumps(actual, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert actual == json.loads(REFERENCIA.read_text(encoding="utf-8"))


@con_mathcat
def test_la_coma_es_decimal() -> None:
    motor = MotorCMU()
    decimal = a_unicode(motor.latex_a_braille("3,5"))
    assert decimal == "⠼⠉⠂⠑"  # un solo signo de número: no son dos números separados
    assert a_unicode(motor.sympy_a_braille(Float(3.5))) == decimal


@con_mathcat
@pytest.mark.parametrize(("expresion", "latex"), [
    (X**3 - 3 * X, "x^3-3x"), (sqrt(X), r"\sqrt{x}"), (pi, r"\pi"),
    (raiz(X, Rational(3)), r"\sqrt[3]{x}"),
    (sin(X), r"\operatorname{sen}(x)"), (log(X), r"\ln(x)"),
])
def test_sympy_da_lo_mismo_que_latex(expresion, latex: str) -> None:
    motor = MotorCMU()
    assert motor.sympy_a_braille(expresion) == motor.latex_a_braille(latex)


@con_mathcat
def test_mathml_directo() -> None:
    mathml = "<math><msup><mi>x</mi><mn>2</mn></msup></math>"
    assert MotorCMU().mathml_a_braille(mathml) == MotorCMU().latex_a_braille("x^2")


@con_mathcat
def test_se_carga_una_vez_y_sirve_desde_varios_hilos() -> None:
    assert MotorCMU()._mathcat is MotorCMU()._mathcat
    esperado = MotorCMU().latex_a_braille("x^2")
    with ThreadPoolExecutor(4) as hilos:
        resultados = list(hilos.map(lambda _: MotorCMU().latex_a_braille("x^2"), range(20)))
    assert resultados == [esperado] * 20


@con_mathcat
@pytest.mark.parametrize(("latex", "mensaje"), [
    ("  ", "vacía"), (r"\frac{1", "completa"), (r"\noexiste x", "noexiste"),
    (r"\left(x", "."),
])
def test_latex_con_errores(latex: str, mensaje: str) -> None:
    with pytest.raises(ErrorMatematicas, match=mensaje):
        MotorCMU().latex_a_braille(latex)
    assert MotorCMU().latex_a_braille("x")  # el motor sigue sirviendo


@con_mathcat
def test_mathml_mal_formado() -> None:
    with pytest.raises(ErrorMatematicas, match="completa"):
        MotorCMU().mathml_a_braille("<math><mi>x</math>")


def test_sin_biblioteca_explica_la_solucion(tmp_path: Path) -> None:
    with pytest.raises(ErrorMatematicas, match="Vuelva a instalar"):
        MotorCMU(tmp_path)


def test_biblioteca_danada_explica_la_solucion(tmp_path: Path) -> None:
    (tmp_path / "Rules").mkdir()
    (tmp_path / f"{matematicas.MODULO}.pyd").write_bytes(b"no es una biblioteca")
    with pytest.raises(ErrorMatematicas, match="No se puede iniciar"):
        MotorCMU(tmp_path)


@con_mathcat
def test_logaritmo_en_otra_base() -> None:
    motor = MotorCMU()
    assert motor.sympy_a_braille(log(X) / log(10)) == motor.latex_a_braille(r"\log_{10}(x)")
