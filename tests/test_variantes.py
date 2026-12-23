"""Variantes: datos por alumno, restricciones, solución calculada y archivo de la ficha."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import comprobar_documento
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.formato import abrir_ficha, guardar_ficha
from imabraille.nucleo.fichas.modelo import (
    Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialArchivo, Version,
)
from imabraille.nucleo.fichas.variantes import (
    CampoVariable, ParametroVariable, Restriccion, TipoRestriccion, Variantes, azar_de, generar,
)
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.operaciones import X
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
ANA, LUIS = (Alumno(nombre, Grupo("3 B"), id=n) for n, nombre in ((1, "Ana"), (2, "Luis")))
SEMILLA = 7
GRAFICA = EstadoGrafica(
    (DatosFuncion((DatosTramo("cuadratica"),), oculta=True),), (), PAGINA,
    DatosVentana("-4", "4", "-2", "10", "1", "2"), OpcionesGrafica(), Tabla.ESPANOL)
FIGURA = EstadoFigura(
    (DatosElemento("poligono", {"vertices": "A = 0; 0\nB = 6; 0\nC = 2; 5"}),),
    DatosPlano(), PAGINA, Tabla.ESPANOL)
A, B, C = (
    ParametroVariable("a", "-3", "3"), ParametroVariable("b", "-6", "6"),
    ParametroVariable("c", "-9", "9"))
CAMPOS = tuple(CampoVariable(0, letra, f"{{{letra}}}") for letra in "abc")
CUADRATICA = Variantes((A, B, C), CAMPOS, (
    Restriccion(TipoRestriccion.NO_CERO, "a"), Restriccion(TipoRestriccion.RAICES_ENTERAS),
    Restriccion(TipoRestriccion.DISCRIMINANTE)))


def _ficha(tmp_path: Path, estado, variantes: Variantes, enunciado: str, **campos) -> Ficha:
    ruta = tmp_path / "m.imabraille"
    guardar_proyecto(estado, ruta)
    ejercicio = Ejercicio(enunciado, MaterialArchivo(ruta), variantes=variantes, **campos)
    return Ficha(Cabecera("Ficha"), (ejercicio, ejercicio), PAGINA, semilla=SEMILLA)


def _tinta(hojas) -> str:
    comprobar_documento(hojas, PAGINA)
    return " ".join(linea.strip() for h in hojas if hasattr(h, "tinta") for linea in h.tinta)


def test_mismo_alumno_misma_variante_y_otro_distinta() -> None:
    def valores(semilla: int, alumno: Alumno | None) -> dict:
        return dict(generar(CUADRATICA, GRAFICA, azar_de(semilla, alumno)).valores)

    assert valores(SEMILLA, ANA) == valores(SEMILLA, ANA)
    assert valores(SEMILLA, ANA) == valores(SEMILLA, replace(ANA, nombre="Ana M."))
    assert valores(SEMILLA, ANA) != valores(SEMILLA, LUIS)
    assert valores(SEMILLA, ANA) != valores(SEMILLA + 2, ANA)
    assert valores(SEMILLA, None) == valores(SEMILLA, None)


def test_restricciones() -> None:
    azar = azar_de(SEMILLA, ANA)
    for _ in range(25):
        valores = generar(CUADRATICA, GRAFICA, azar).valores
        a, b, c = (int(valores[letra]) for letra in "abc")
        assert a != 0 and b * b - 4 * a * c > 0
        raices = np.roots([a, b, c])
        assert np.allclose(raices, np.rint(raices))


def test_sin_variante_valida() -> None:
    una = replace(CUADRATICA, datos=(ParametroVariable("a", lista=("1",)), B, ParametroVariable(
        "c", lista=("50",))))
    with pytest.raises(ErrorFicha, match="ninguna variante válida en 200 intentos"):
        generar(una, GRAFICA, azar_de(SEMILLA, ANA))
    # Un cuadrilátero que se cruza nunca se puede dibujar: el aviso dice por qué.
    imposible = Variantes((A,), (CampoVariable(0, "vertices", "0; 0\n4; 4\n4; 0\n0; 4\n{a}; {a}"),))
    with pytest.raises(ErrorFicha, match="ninguna variante válida.* Elemento 1"):
        generar(imposible, FIGURA, azar_de(SEMILLA, ANA))


def test_valores_de_un_dato() -> None:
    assert ParametroVariable("a", "1", "5").valores() == ("1", "2", "3", "4", "5")
    assert ParametroVariable("a", "-1", "0", "0,5").valores() == ("-1", "-0,5", "0")
    assert ParametroVariable("a", "0", "1", "1/3").valores() == ("0", "1/3", "2/3", "1")
    assert ParametroVariable("a", "1", "6", "2").valores() == ("1", "3", "5")
    assert ParametroVariable("a", lista=("raiz(2)", "3")).valores() == ("raiz(2)", "3")


def test_el_dato_va_entre_parentesis() -> None:
    dato = ParametroVariable("k", lista=("-2",))
    variantes = Variantes((dato,), (CampoVariable(0, "c", "3{k}^2"),))
    tramo, = generar(variantes, GRAFICA, azar_de(0, None)).estado.funciones[0].tramos
    assert tramo.expresion().subs(X, 0) == 12


@pytest.mark.parametrize(("crear", "error"), [
    (lambda: ParametroVariable("2a", "1", "2"), "no vale como nombre"),
    (lambda: ParametroVariable("a", "5", "1"), "paso debe ser mayor"),
    (lambda: ParametroVariable("a", "1", "5", "0"), "paso debe ser mayor"),
    (lambda: ParametroVariable("a", "0", "5000"), "más de 1000 valores"),
    (lambda: ParametroVariable("a", lista=("x",)), "Dato a"),
    (lambda: Variantes((), ()), "al menos un dato"),
    (lambda: Variantes((A, A), ()), "nombres distintos"),
    (lambda: Variantes((A,), (CampoVariable(0, "b", "{b}"),)), "no tienen el dato «b»"),
    (lambda: Ejercicio("Uno.", variantes=CUADRATICA), "necesitan una gráfica"),
    (lambda: generar(Variantes((A,), (CampoVariable(1, "a", "{a}"),)), GRAFICA, azar_de(0, None)),
     "no tiene el campo «a»"),
    (lambda: generar(Variantes((A,), (CampoVariable(0, "m", "{a}"),)), GRAFICA, azar_de(0, None)),
     "no tiene el campo «m»"),
    (lambda: generar(
        Variantes((A,), (), (Restriccion(TipoRestriccion.RAICES_ENTERAS),)), FIGURA,
        azar_de(0, None)), "solo se pueden pedir"),
    (lambda: generar(CUADRATICA, replace(GRAFICA, anadidos=frozenset({(1, 1)})), azar_de(0, None)),
     "editados a mano"),
    (lambda: generar(CUADRATICA, object(), azar_de(0, None)), "solo se pueden usar"),
])
def test_datos_no_validos(crear, error: str) -> None:
    with pytest.raises(ErrorFicha, match=error):
        crear()


def test_ficha_con_funciones(tmp_path: Path) -> None:
    ficha = _ficha(
        tmp_path, GRAFICA, CUADRATICA, "Representa con a = {a}, b = {b} y c = {c}.",
        solucion="Corta al eje y en {c}.")
    azar = azar_de(SEMILLA, ANA)
    primero, segundo = (generar(CUADRATICA, GRAFICA, azar).valores for _ in range(2))
    hojas = componer(ficha, alumno=ANA)
    alumno, solucion = _tinta(hojas), _tinta(componer(ficha, Version.SOLUCIONARIO, ANA))
    for numero, v in enumerate((primero, segundo), 1):
        enunciado = f"{numero}. Representa con a = {v['a']}, b = {v['b']} y c = {v['c']}."
        assert enunciado in alumno and enunciado in solucion
        assert f"Solución: Corta al eje y en {v['c']}." in solucion
    assert "Solución" not in alumno and "Dominio" not in alumno
    assert "Dominio" in solucion and "decreciente" in solucion.lower()
    assert _tinta(componer(ficha, alumno=LUIS)) != alumno
    assert all(e.eje or e.identificador == "numero-de-ejercicio"
               for e in hojas[1].origen.elementos)


def test_ficha_con_figuras(tmp_path: Path) -> None:
    dato = ParametroVariable("x", "3", "9")
    variantes = Variantes((dato,), (CampoVariable(0, "vertices", "A = 0; 0\nB = {x}; 0\nC = 0; 4"),))
    ficha = _ficha(tmp_path, FIGURA, variantes, "La base mide {x}. ¿Y el área?")
    x = generar(variantes, FIGURA, azar_de(SEMILLA, ANA)).valores["x"]
    assert f"La base mide {x}." in _tinta(componer(ficha, alumno=ANA))
    solucion = _tinta(componer(ficha, Version.SOLUCIONARIO, ANA))
    assert "Solución:" in solucion and f"Área: {2 * int(x)}." in solucion


def test_ida_y_vuelta(tmp_path: Path) -> None:
    ficha = _ficha(tmp_path, GRAFICA, CUADRATICA, "Representa con a = {a}.")
    guardar_ficha(ficha, tmp_path / "f.imaficha")
    abierta = abrir_ficha(tmp_path / "f.imaficha")
    assert abierta.semilla == SEMILLA
    assert [e.variantes for e in abierta.ejercicios] == [CUADRATICA] * 2
    assert _tinta(componer(abierta, alumno=ANA)) == _tinta(componer(ficha, alumno=ANA))
