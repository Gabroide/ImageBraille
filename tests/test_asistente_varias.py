"""Asistente con varias funciones y regiones, sin abrir ventanas."""

from functools import cache

import pytest
from sympy import sqrt

from imabraille.gui.graficas.recorrido import Paso, Recorrido
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.definicion import (
    GENERAL, INFERIOR, SUPERIOR, DatosLimite, DatosTramo, DatosVentana, ErrorDatos,
)
from imabraille.nucleo.funciones.definicion_grafica import DatosRegion, texto_numero
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.estudio_grafica import (
    EstudioGrafica, estudiar_grafica, redactar_grafica,
)
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.modelo import Estilo, Grafica
from imabraille.nucleo.funciones.numeros import Valor, valor_exacto
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.funciones.regiones import TipoRegion
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Trama

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
A_TROZOS = "|"  # separa los tramos de una función: antes de x = 0 y desde ahí


@cache
def estudio(grafica: Grafica) -> EstudioGrafica:
    return estudiar_grafica(grafica, PAGINA)


def escribir(r: Recorrido, expresion: str) -> None:
    """Una función, desde el primer paso hasta la lista."""
    assert r.paso is Paso.TIPO
    antes, *despues = expresion.split(A_TROZOS)
    r.a_trozos = bool(despues)
    r.avanzar()
    cero = DatosLimite(False, "0")
    r.actual = DatosTramo("libre", {"expresion": antes}, superior=cero)
    assert r.avanzar() == {}
    for tramo in despues:
        r.anadir()
        r.avanzar()
        r.actual = DatosTramo("libre", {"expresion": tramo}, DatosLimite(False, "0", True))
        assert r.avanzar() == {}
    if despues:
        assert r.avanzar() == {}
    assert r.paso is Paso.FUNCIONES


def con_funciones(*expresiones: str) -> Recorrido:
    r = Recorrido()
    for numero, expresion in enumerate(expresiones):
        if numero:
            assert r.anadir_funcion() == ""
        escribir(r, expresion)
    return r


def en_regiones(*expresiones: str) -> Recorrido:
    r = con_funciones(*expresiones)
    r.avanzar()
    r.poner_estudio(r.grafica(), estudio(r.grafica()))
    assert r.avanzar() == {} and r.paso is Paso.REGIONES
    return r


def test_filas_de_las_funciones():
    r = con_funciones("x+2", "x^2", "x|x+1")
    assert r.textos_funciones() == [
        "Función a: x más 2, continua",
        "Función b: x al cuadrado, discontinua",
        "Función c: a trozos, x; x más 1, punteada",
    ]
    r.formulas = Escritura.SIGNOS
    assert r.textos_funciones()[1] == "Función b: x², discontinua"
    assert con_funciones("x^2").textos_funciones() == ["Función f: x al cuadrado, continua"]


def test_no_se_pueden_anadir_mas_de_tres():
    r = con_funciones("x", "x+1", "x+2")
    antes = list(r.funciones)
    assert "3 como máximo" in r.anadir_funcion()
    assert r.paso is Paso.FUNCIONES and r.funciones == antes


def test_sin_funciones_no_se_avanza():
    r = con_funciones("x")
    r.eliminar_funcion(0)
    assert r.textos_funciones() == [] and r.funcion_elegida is None
    assert GENERAL in r.avanzar() and r.paso is Paso.FUNCIONES


def test_editar_una_funcion_conserva_su_lugar_y_su_estilo():
    r = con_funciones("x", "x|x+1")
    r.editar_funcion(1)
    assert r.paso is Paso.TRAMOS and len(r.tramos) == 2
    assert r.titulo() == "Paso 3 de 7. Tramos de la función b"
    r.avanzar()
    r.editar_funcion(0)
    assert r.titulo() == "Paso 2 de 6. Parámetros de la función a, expresión libre"
    r.actual = r.actual.con_parametro("expresion", "x^3")
    r.avanzar()
    assert r.textos_funciones() == [
        "Función a: x al cubo, continua", "Función b: a trozos, x; x más 1, discontinua"]


def test_volver_desde_una_funcion_nueva_no_cambia_la_lista():
    r = con_funciones("x", "x+1")
    antes = list(r.funciones)
    r.anadir_funcion()
    assert r.titulo() == "Paso 1 de 6. Tipo de la función c"
    assert r.puede_volver
    r.volver()
    assert r.paso is Paso.FUNCIONES and r.funciones == antes and r.funcion_elegida == 1


def test_cambiar_estilo_lo_intercambia_si_lo_lleva_otra():
    r = con_funciones("x", "x+1")
    assert r.cambiar_estilo(0) == 1
    assert [f.estilo for f in r.funciones] == [Estilo.DISCONTINUA, Estilo.CONTINUA]
    assert r.cambiar_estilo(0) is None
    assert [f.estilo for f in r.funciones] == [Estilo.PUNTEADA, Estilo.CONTINUA]


def test_estudio_con_un_nodo_por_funcion_y_otro_de_cortes():
    grafica = con_funciones("x^2", "x+2").grafica()
    nodos = redactar_grafica(grafica, estudio(grafica), Escritura.SIGNOS)
    assert [seccion.titulo for seccion, _ in nodos] == [
        "Función a, línea continua", "Función b, línea discontinua",
        "Puntos de corte, de izquierda a derecha"]
    assert all(len(dentro) > 5 for _, dentro in nodos[:2])
    cortes = nodos[2][0].frases
    assert len(cortes) == 3 and "≤ x ≤" in cortes[-1]
    una = con_funciones("x^2").grafica()
    assert all(not dentro for _, dentro in redactar_grafica(una, estudio(una), Escritura.PALABRAS))


def test_region_nueva_entre_los_dos_primeros_cortes():
    r = en_regiones("x^2", "2")
    r.regiones.nueva()
    actual = r.regiones.actual
    assert (actual.tipo, actual.funcion, actual.otra) == (TipoRegion.ENTRE, 0, 1)
    assert (actual.inferior, actual.superior) == ("-raiz(2)", "raiz(2)")
    r.paso = Paso.REGION
    assert r.titulo() == "Paso 5 de 6. Región 1"
    assert r.avanzar() == {} and r.paso is Paso.REGIONES
    assert r.regiones.textos() == [
        "Región 1: entre las curvas a y b, de x igual a menos raíz de 2 "
        "(aproximadamente menos 1,414) a x igual a raíz de 2 (aproximadamente 1,414), "
        "rayado horizontal"]
    r.regiones.nueva()
    assert r.regiones.actual.trama is not actual.trama


def test_los_limites_escritos_se_conservan_al_cambiar_de_tipo():
    r = en_regiones("x^2", "2")
    r.regiones.nueva()
    r.regiones.cambiar(tipo=TipoRegion.BAJO)
    assert r.regiones.actual.otra is None and r.regiones.actual.inferior == ""
    r.regiones.cambiar(inferior="1")
    r.regiones.cambiar(tipo=TipoRegion.ENTRE, funcion=1)
    actual = r.regiones.actual
    assert (actual.otra, actual.inferior, actual.superior) == (0, "1", "")


@pytest.mark.parametrize(
    ("tipo", "inferior", "superior", "campos"),
    [
        (TipoRegion.BAJO, "", "", {INFERIOR, SUPERIOR}),
        (TipoRegion.BAJO, "0", "x", {SUPERIOR}),
        (TipoRegion.BAJO, "2", "1", {SUPERIOR}),
        (TipoRegion.ENCIMA, "", "1", {INFERIOR}),
        (TipoRegion.ENTRE, "0", "1", {GENERAL}),  # falta la otra función
    ],
)
def test_region_no_valida(tipo: TipoRegion, inferior: str, superior: str, campos: set[str]):
    with pytest.raises(ErrorDatos) as error:
        DatosRegion(tipo, 0, Trama.DENSO, None, inferior, superior).construir("ab")
    assert set(error.value.errores) == campos


def test_una_inecuacion_puede_no_tener_limites():
    region = DatosRegion(TipoRegion.DEBAJO, 1, Trama.DENSO).construir("ab")
    assert (region.clave, region.desde, region.hasta) == ("b", None, None)


def test_una_region_no_valida_no_entra_en_la_lista():
    r = en_regiones("x^2")
    r.regiones.nueva()
    assert r.regiones.actual.tipo is TipoRegion.BAJO
    r.paso = Paso.REGION
    assert set(r.avanzar()) == {INFERIOR, SUPERIOR} and r.paso is Paso.REGION
    r.volver()
    assert r.paso is Paso.REGIONES and r.regiones.lista == []


def test_eliminar_una_funcion_quita_sus_regiones_y_ajusta_las_demas():
    r = en_regiones("x^2", "x+2", "3")
    for region in (
        DatosRegion(TipoRegion.BAJO, 0, Trama.DENSO, None, "0", "1"),
        DatosRegion(TipoRegion.ENTRE, 1, Trama.DISPERSO, 2, "0", "1"),
    ):
        r.regiones.nueva()
        r.regiones.actual = region
        r.regiones.guardar()
    assert r.eliminar_funcion(0) == 1
    assert [(x.funcion, x.otra) for x in r.regiones.lista] == [(0, 1)]


@pytest.mark.parametrize(
    ("valor", "texto"),
    [
        (valor_exacto(1 / sqrt(2)), "raiz(2)/2"), (Valor(-1.5), "-1,5"),
        (Valor(0.0000123), "0,0000123"),
    ],
)
def test_numeros_que_se_pueden_volver_a_leer(valor: Valor, texto: str):
    assert texto_numero(valor) == texto


def test_de_los_pasos_al_trabajo_de_impresion():
    r = en_regiones("x^2", "16")  # con «x+2» no cabría la trama en la ventana automática
    r.regiones.nueva()
    r.regiones.guardar()
    hecho = r.estudio()
    estado = EstadoGrafica(
        tuple(r.funciones), tuple(r.regiones.lista), PAGINA, DatosVentana.desde(hecho.ventana),
        OpcionesGrafica(), Tabla.ESPANOL)
    terminada = terminar(estado, hecho.estudios)
    assert terminada.grafica.regiones and terminada.grafica.avisos == ()
    paginas = componer(terminada.estudios, terminada.grafica, estado.opciones, estado.tabla)
    leidas = decodificar(generar_documento(paginas, PAGINA, 1, 1)).a_paginas(PAGINA)
    assert len(leidas) == len(paginas) > 1
