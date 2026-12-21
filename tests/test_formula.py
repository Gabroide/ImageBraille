"""Fórmulas con signos matemáticos y su uso en el informe y en la configuración."""

import json
import re

import pytest

from imabraille.nucleo.configuracion import (
    Configuracion,
    cargar_configuracion,
    guardar_configuracion,
)
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar, leer_numero
from imabraille.nucleo.funciones.formula import expresion_escrita, funcion_escrita, tramo_escrito
from imabraille.nucleo.funciones.informe import redactar
from imabraille.nucleo.funciones.modelo import Funcion, Limite, Tramo
from imabraille.nucleo.funciones.textos import Escritura

SIGNOS = Escritura.SIGNOS


@pytest.mark.parametrize(("texto", "esperado"), [
    ("x^2-4", "x² - 4"),
    ("-x^12+2x", "-x¹² + 2x"),
    ("3/4x", "3x/4"),
    ("-1/2", "-1/2"),
    ("(x+1)/(x-2)", "(x + 1)/(x - 2)"),
    ("1/(x(x-1))", "1/(x·(x - 1))"),
    ("-(x+1)^2", "-(x + 1)²"),
    ("2raiz(x)", "2√x"),
    ("2raiz(x-1;3)", "2·³√(x - 1)"),
    ("raiz(2)", "√2"),
    ("3e^(2x+1)", "3e^(2x + 1)"),
    ("2*3^x", "2·3^x"),
    ("x*sen(pi*x)", "x·sen(π·x)"),
    ("ln(x)/x", "ln(x)/x"),
    ("5log(x;2)", "5log₂(x)"),
    ("abs(x-3)+1", "|x - 3| + 1"),
    ("cos(x)^2", "(cos(x))²"),
])
def test_expresiones_con_signos(texto, esperado):
    assert expresion_escrita(interpretar(texto), SIGNOS) == esperado


def test_tramos_con_signos():
    x2, dos, tres = interpretar("x^2"), leer_numero("2"), leer_numero("-3")
    assert tramo_escrito(Tramo(x2), SIGNOS) == "f(x) = x²"
    assert tramo_escrito(Tramo(x2, superior=Limite(dos, True)), SIGNOS) == "f(x) = x², si x ≤ 2"
    assert tramo_escrito(Tramo(x2, Limite(dos)), SIGNOS) == "f(x) = x², si x > 2"
    entre = Tramo(x2, Limite(tres, True), Limite(dos))
    assert tramo_escrito(entre, SIGNOS) == "f(x) = x², si -3 ≤ x < 2"
    assert funcion_escrita(Funcion((entre,), "g"), SIGNOS) == "g(x) = x², si -3 ≤ x < 2"


def test_informe_con_signos_y_por_defecto_con_palabras():
    funcion = Funcion((Tramo(interpretar("x^2-2")),))
    estudio = estudiar(funcion)
    frases = [f for s in redactar(funcion, estudio, escritura=SIGNOS) for f in s.frases]
    assert frases[0] == "f(x) = x² - 2."
    assert "Corta el eje x en x = √2 ≈ 1,414." in frases
    assert "Corta el eje y en y = -2." in frases
    assert "al cuadrado" in redactar(funcion, estudio)[0].frases[0]


def _frases(*tramos):
    funcion = Funcion(tramos)
    return {f for s in redactar(funcion, estudiar(funcion), escritura=SIGNOS) for f in s.frases}


def test_condiciones_del_informe_con_signos():
    assert {
        "Dominio: x ∈ ℝ.", "Recorrido: y ≥ -2.", "Es decreciente para x < 0.",
        "f(x) < 0 si -√2 (≈ -1,414) < x < √2 (≈ 1,414).", "Es par: f(-x) = f(x).",
        "Mínimo absoluto: y = -2, en x = 0.", "Mínimo relativo en x = 0; y = -2.",
    } <= _frases(Tramo(interpretar("x^2-2")))
    assert {
        "Dominio: x ∈ ℝ - {1/2 (0,5)}.", "Asíntota vertical: x = 1/2 = 0,5.",
        "Asíntota horizontal hacia los dos lados: y = 0.",
    } <= _frases(Tramo(interpretar("1/(2x-1)")))
    cero = Limite(leer_numero("0"))
    assert (
        "Discontinuidad en x = 0, de salto finito: por la izquierda, f(x) → 0; "
        "por la derecha, f(x) → 1; en ese punto, f(x) = 1."
    ) in _frases(
        Tramo(interpretar("x^2"), superior=cero),
        Tramo(interpretar("x+1"), Limite(cero.valor, True)))


@pytest.mark.parametrize("texto", [
    "x^3-3x", "1/x", "2sen(x)", "abs(x)-1", "(x^2+1)/(x-1)", "x^5-x-1", "raiz(x)", "x*sen(x)"])
def test_con_signos_no_quedan_relaciones_con_palabras(texto):
    for frase in _frases(Tramo(interpretar(texto))):
        assert not re.search("igual|mayor|menor|infinito|menos|números reales|= ≈", frase), frase


def test_la_eleccion_se_recuerda_y_falta_en_archivos_antiguos(tmp_path):
    ruta = tmp_path / "configuracion.json"
    guardar_configuracion(Configuracion(formulas=SIGNOS), ruta)
    assert cargar_configuracion(ruta).formulas is SIGNOS
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["formulas"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()
