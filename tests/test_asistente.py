"""Lógica del asistente de gráficas sin abrir ventanas: tramos, validación y función final."""

import pytest

from imabraille.nucleo.funciones.definicion import (
    GENERAL,
    INFERIOR,
    SUPERIOR,
    DatosLimite,
    DatosTramo,
    DatosVentana,
    ErrorDatos,
    texto_escala,
    texto_tramo,
)
from imabraille.gui.graficas.recorrido import Paso, Recorrido
from imabraille.nucleo.funciones.estudio_grafica import EstudioGrafica
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.modelo import Funcion, Tramo
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.ventana import Escala, ErrorVentana, Ventana
from imabraille.nucleo.pagina import Pagina

A4 = Pagina.desde_formato("A4")


def _en(valor: str, incluido: bool = False) -> DatosLimite:
    return DatosLimite(False, valor, incluido)


def _errores(datos: DatosTramo) -> dict[str, str]:
    with pytest.raises(ErrorDatos) as error:
        datos.construir()
    return error.value.errores


def _tres_tramos() -> Recorrido:
    """x² hasta 0; x entre 0 y 2; 3 desde 2, escritos con los pasos del asistente."""
    r = Recorrido()
    r.a_trozos = True
    r.actual = r.actual.con_tipo("cuadratica")
    assert r.avanzar() == {}
    r.actual = DatosTramo("cuadratica", superior=_en("0"))
    assert r.avanzar() == {} and r.paso is Paso.TRAMOS
    r.anadir()
    assert r.avanzar() == {}
    r.actual = DatosTramo("lineal", inferior=r.actual.inferior, superior=_en("2"))
    assert r.avanzar() == {}
    r.anadir()
    assert r.avanzar() == {}
    r.actual = r.actual.con_tipo("libre").con_parametro("expresion", "3")
    assert r.avanzar() == {}
    return r


def test_texto_de_cada_tramo():
    assert _tres_tramos().textos_tramos() == [
        "Tramo 1: x al cuadrado, desde menos infinito, excluido, hasta 0, excluido",
        "Tramo 2: x, desde 0, incluido, hasta 2, excluido",
        "Tramo 3: 3, desde 2, incluido, hasta más infinito, excluido",
    ]


def test_lista_de_tramos_con_signos():
    r = _tres_tramos()
    r.formulas = Escritura.SIGNOS
    assert r.textos_tramos()[0] == "Tramo 1: f(x) = x², si x < 0"


def test_texto_de_tramo_con_limites_negativos():
    tramo = DatosTramo(inferior=_en("-3/2", True), superior=_en("pi")).construir()
    assert texto_tramo(2, tramo, Escritura.PALABRAS) == (
        "Tramo 2: x, desde menos 3 partido por 2, incluido, hasta pi, excluido")
    assert texto_tramo(2, tramo, Escritura.SIGNOS) == (
        "Tramo 2: f(x) = x, si -3/2 ≤ x < π")


def test_funcion_de_tres_tramos():
    r = _tres_tramos()
    funcion = r.funcion()
    assert [t.expresion for t in funcion.tramos] == [interpretar(t) for t in ("x^2", "x", "3")]
    assert [t.inferior.incluido for t in funcion.tramos] == [False, True, True]
    assert r.avanzar() == {} and r.paso is Paso.FUNCIONES
    assert r.avanzar() == {} and r.paso is Paso.ESTUDIO


def test_una_funcion_no_usa_los_limites():
    r = Recorrido()
    r.actual = DatosTramo("cuadratica", {"a": "2", "c": "-1,5"}, superior=_en("no vale"))
    assert r.funcion() == Funcion((Tramo(interpretar("2x^2-1,5")),))


def test_errores_de_parametros_y_limites_a_la_vez():
    errores = _errores(DatosTramo("cuadratica", {"a": "0", "b": "2+"}, _en("x"), _en("")))
    assert set(errores) == {"a", "b", INFERIOR, SUPERIOR}
    assert errores["a"] == "El parámetro a debe ser distinto de 0"
    assert errores[SUPERIOR] == "Límite superior: Falta escribir un valor"


def test_error_que_depende_de_dos_parametros():
    errores = _errores(DatosTramo("logaritmica", {"c": "0", "d": "0"}))
    assert set(errores) == {"d"}


def test_limites_al_reves():
    assert set(_errores(DatosTramo(inferior=_en("2"), superior=_en("1")))) == {SUPERIOR}


def test_no_se_avanza_con_parametros_no_validos():
    r = Recorrido()
    r.avanzar()
    r.actual = DatosTramo("lineal", {"m": "("})
    assert set(r.avanzar()) == {"m"}
    assert r.paso is Paso.PARAMETROS
    r.actual = DatosTramo("lineal", {"m": "2"})
    assert r.avanzar() == {} and r.paso is Paso.FUNCIONES


def test_no_se_avanza_con_tramos_que_se_solapan_ni_sin_tramos():
    r = _tres_tramos()
    r.editar(1)
    r.actual = DatosTramo("lineal", inferior=_en("-1"), superior=_en("2"))
    assert r.avanzar() == {}
    assert r.avanzar() == {GENERAL: "Los tramos 1 y 2 se solapan"}
    assert r.paso is Paso.TRAMOS
    for _ in range(3):
        r.eliminar(0)
    assert r.avanzar() == {GENERAL: "La función necesita al menos un tramo"}
    r.volver()
    assert r.paso is Paso.TIPO and not r.puede_volver


def test_no_se_avanza_sin_el_estudio_de_la_funcion_actual():
    r = Recorrido()
    r.avanzar(), r.avanzar(), r.avanzar()
    assert GENERAL in r.avanzar()
    estudio = EstudioGrafica((), Ventana(-5, 5, -5, 5, 1, 1), ())
    r.poner_estudio(r.grafica(), estudio)
    assert r.avanzar() == {} and r.paso is Paso.REGIONES
    assert r.avanzar() == {} and r.paso is Paso.VENTANA
    r.volver(), r.volver(), r.volver()
    assert r.paso is Paso.FUNCIONES and r.cambiar_estilo(0) is None
    assert r.estudio() is estudio  # el estilo no cambia el estudio
    r.volver()
    r.actual = r.actual.con_parametro("m", "5")
    r.avanzar()
    assert r.paso is Paso.FUNCIONES and r.estudio() is None


def test_volver_desde_un_tramo_nuevo_no_cambia_la_lista():
    r = _tres_tramos()
    antes = list(r.tramos)
    r.anadir()
    r.avanzar()
    r.volver()
    assert r.paso is Paso.TIPO
    r.volver()
    assert r.paso is Paso.TRAMOS and r.tramos == antes and r.elegido == 2


def test_mover_y_eliminar_tramos():
    r = _tres_tramos()
    uno, dos, tres = r.tramos
    assert r.mover(0, 1) and r.tramos == [dos, uno, tres] and r.elegido == 1
    assert not r.mover(0, -1) and not r.mover(2, 1)
    r.eliminar(2)
    assert r.tramos == [dos, uno] and r.elegido == 1


def test_titulos_con_numero():
    r = Recorrido()
    assert r.titulo() == "Paso 1 de 6. Tipo de función"
    r.avanzar()
    assert r.titulo() == "Paso 2 de 6. Parámetros, lineal"
    r = _tres_tramos()
    assert r.titulo() == "Paso 3 de 7. Tramos"
    r.anadir()
    assert r.titulo() == "Paso 1 de 7. Tipo de función del tramo 4"
    r.volver()
    r.editar(0)
    assert r.titulo() == "Paso 2 de 7. Parámetros del tramo 1, cuadrática"


def test_ventana_ida_y_vuelta_sin_exponentes():
    ventana = Ventana(-0.00002, 0.00002, -2.5, 1e12, 0.00001, 1e11)
    datos = DatosVentana.desde(ventana)
    assert datos.x_min == "-0,00002" and datos.y_max == "1000000000000"
    assert datos.construir(A4) == ventana


def test_ventana_con_paso_vacio_y_constantes():
    ventana = DatosVentana("-2pi", "2pi", "-2", "2", "pi/2", " ").construir(A4)
    assert ventana.x_max == pytest.approx(6.2831853)
    assert ventana.paso_y > 0


def test_errores_de_la_ventana():
    with pytest.raises(ErrorDatos) as error:
        DatosVentana("", "5", "x", "5", "1", "1").construir(A4)
    assert set(error.value.errores) == {"x_min", "y_min"}
    with pytest.raises(ErrorVentana):
        DatosVentana("5", "1", "-5", "5", "1", "1").construir(A4)


def test_texto_de_la_escala():
    escala = Escala(Ventana(-5, 5, -10, 10, 1, 2), A4)
    mm_x, mm_y = escala.mm_por_unidad_x, 2 * escala.mm_por_unidad_y
    assert texto_escala(escala, Escritura.PALABRAS) == (
        f"Escala: x de menos 5 a 5, marcas cada 1 ({mm_x:g} mm); ".replace(".", ",")
        + f"y de menos 10 a 10, marcas cada 2 ({round(mm_y, 1):g} mm)".replace(".", ","))
    assert texto_escala(escala, Escritura.SIGNOS).startswith("Escala: -5 ≤ x ≤ 5, marcas cada 1 (")
