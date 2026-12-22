"""Asistente de figuras sin abrir ventanas: filas, puntos por nombre, marcas y proyecto versión 7."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.gui.geometria.recorrido_figura import Paso, RecorridoFigura
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.geometria.construccion import DosSoluciones
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import ESCALA, DatosPlano, EstadoFigura, terminar_figura
from imabraille.nucleo.geometria.formas import FORMAS, Clase
from imabraille.nucleo.geometria.informe import componer_figura
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import ProyectoNoValido, abrir_proyecto, guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)


def _guardar(r: RecorridoFigura, forma: str, indice: int | None = None, /, **campos: str) -> str:
    """Guarda el elemento como el diálogo y devuelve su fila."""
    propuestos = r.propuesta(forma, indice).campos
    r.guardar(DatosElemento(forma, {**propuestos, **campos}), indice)
    return r.textos()[r.elegido]


def _errores(r: RecorridoFigura, forma: str, /, **campos: str) -> dict[str, str]:
    antes = r.textos()
    with pytest.raises(ErrorDatos) as error:
        _guardar(r, forma, **campos)
    assert r.textos() == antes
    return error.value.errores


@pytest.fixture
def r() -> RecorridoFigura:
    """Triángulo rectángulo con su altura, su ángulo recto y su circunferencia circunscrita."""
    r = RecorridoFigura(PAGINA)
    _guardar(r, "triangulo_lados", a="3", b="4", c="5", rectos="C", trama="rayado horizontal")
    _guardar(r, "altura", desde="C", p="A", q="B")
    _guardar(r, "angulo", vertice="D", uno="A", otro="C")
    _guardar(r, "circunferencia_puntos", p="A", q="B", r="C", nombre_centro="O")
    return r


def test_filas(r: RecorridoFigura) -> None:
    assert r.textos() == [
        "Triángulo ABC: lados 3, 4 y 5; rectángulo en C; ángulo recto marcado: C; "
        "trama rayado horizontal",
        "Segmento CD: longitud 2,4", "Ángulo ADC: 90 grados",
        "Circunferencia de centro O: radio 2,5"]


@pytest.mark.parametrize(("forma", "campos", "fila"), [
    ("punto", {"x": "1/2", "y": "-3"}, "Punto A: x 0,5, y -3"),
    ("segmento_direccion", {"inicio": "A = 0; 0", "direccion": "90", "largo": "2",
                            "iguales": "2", "paralelo": "sí"},
     "Segmento A: longitud 2; marca de lado igual, con 2 trazos; "
     "marca de paralela, con flecha"),
    ("recta", {"inicio": "0; 0", "fin": "B = 1; 2"}, "Recta B: por x 0, y 0 y por B"),
    ("rectangulo", {"base": "4", "altura": "2,5", "iguales_1": "BA, CD", "iguales_2": "BC DA"},
     "Rectángulo ABCD: lados 4 y 2,5; lados iguales, con 1 trazo: AB y CD; "
     "lados iguales, con 2 trazos: BC y DA"),
    ("cuadrado", {"lado": "raiz(2)", "rectos": "todos"},
     "Cuadrado ABCD: lado √2; ángulo recto marcado: A, B, C y D"),
    ("rombo", {"lado": "3", "angulo": "60"}, "Rombo ABCD: lado 3; ángulo A de 60 grados"),
    ("poligono", {"vertices": "A = 0;0\n\nB = 2;0\nC = 0;1,5", "paralelos": ""},
     "Polígono de 3 lados ABC: lados 2, 2,5 y 1,5"),
    ("regular_lado", {"lado": "2"}, "Polígono regular de 6 lados: lado 2"),
    ("sector", {"radio": "3", "hasta": "90", "nombre": "s", "trama": "cuadrícula"},
     "Sector s: centro en x 0, y 0; radio 3; de 0 a 90 grados; trama cuadrícula"),
    ("elipse", {"semieje_a": "3", "semieje_b": "2", "giro": "30"},
     "Elipse: centro en x 0, y 0; semiejes 3 y 2; giro 30 grados"),
])
def test_fila_de_cada_elemento(forma: str, campos: dict[str, str], fila: str) -> None:
    assert _guardar(RecorridoFigura(PAGINA, Escritura.SIGNOS), forma, **campos) == fila


def test_filas_con_palabras() -> None:
    r = RecorridoFigura(PAGINA)
    assert _guardar(r, "cuadrado", lado="raiz(2)") == "Cuadrado ABCD: lado raíz de 2"
    assert _guardar(r, "punto", x="-1", y="0") == "Punto E: x menos 1, y 0"


def test_todas_las_formas_se_construyen() -> None:
    """Cada forma tiene su construcción, y sus valores por defecto son válidos."""
    numeros = {"a": "5", "angulo_a": "40", "angulo": "40", "hasta": "90", "mayor": "6",
               "menor": "3", "texto": "Texto", "vertices": "0; 0\n4; 0\n0; 3"}
    for forma, f in FORMAS.items():
        campos, sitios = {}, iter(("0; 0", "4; 0", "1; 3"))
        for campo in f.datos:
            if campo.clave in numeros:
                campos[campo.clave] = numeros[campo.clave]
            elif campo.clase in (Clase.NUMERO, Clase.POSITIVO) and not campo.defecto:
                campos[campo.clave] = "4"
            elif campo.clase is Clase.PUNTO and not campo.defecto:
                campos[campo.clave] = next(sitios)
        fila = _guardar(RecorridoFigura(PAGINA), forma, **campos)
        assert fila.startswith(f.elemento.removesuffix(" marcado")), forma


# Puntos por su nombre

def test_los_puntos_siguen_al_elemento_que_los_define(r: RecorridoFigura) -> None:
    _guardar(r, "triangulo_lados", 0, a="6", b="8", c="10", nombres="A, B, C")
    assert r.textos()[1] == "Segmento CD: longitud 4,8"
    assert r.textos()[3] == "Circunferencia de centro O: radio 5"


def test_no_se_borra_un_punto_usado(r: RecorridoFigura) -> None:
    filas = r.textos()
    with pytest.raises(ErrorDatos) as error:
        r.eliminar(0)
    assert error.value.errores[GENERAL] == (
        "No se puede eliminar: segmento CD usa el punto C, que debe estar definido antes.")
    assert r.textos() == filas and r.elegido == 3
    r.eliminar(2)
    r.eliminar(1)  # ya nadie usa D
    assert r.textos() == [filas[0], filas[3]] and r.elegido == 1


def test_no_se_cambia_el_nombre_de_un_punto_usado(r: RecorridoFigura) -> None:
    with pytest.raises(ErrorDatos, match="No se puede cambiar: segmento CD usa el punto C"):
        _guardar(r, "triangulo_lados", 0, a="3", b="4", c="5", nombres="ABX")


def test_un_cambio_no_puede_estropear_a_otro(r: RecorridoFigura) -> None:
    with pytest.raises(ErrorDatos, match="No se puede cambiar, por ángulo ADC: "):
        # Con el ángulo recto en A, el pie de la altura cae en A.
        _guardar(r, "triangulo_ala", 0, angulo_a="90", c="3", angulo_b="45")


def test_mover(r: RecorridoFigura) -> None:
    r.mover(3, -1)
    assert r.elegido == 2 and r.nombre(2) == "Circunferencia de centro O"
    for indice, pasos, motivo in (
        (1, -1, "segmento CD usa el punto C"), (0, -1, "ya está el primero"),
        (3, 1, "ya está el último"),
    ):
        with pytest.raises(ErrorDatos, match=motivo):
            r.mover(indice, pasos)


def test_errores_de_puntos(r: RecorridoFigura) -> None:
    errores = _errores(r, "segmento", inicio="Z", fin="2, 3")
    assert "no hay ningún punto Z definido antes" in errores["inicio"]
    assert "A, B, C" in errores["inicio"] and "«2; 3»" in errores["fin"]
    assert "Ya hay un punto A en otro sitio" in _errores(
        r, "punto", x="7", y="7", nombre="A")[GENERAL]
    _guardar(r, "punto", x="0", y="0", nombre="A")  # en el mismo sitio sí
    # Un elemento solo puede usar los que están antes.
    assert list(r.puntos_antes(1)) == ["A", "B", "C"]


def test_nombres_propuestos(r: RecorridoFigura) -> None:
    assert r.propuesta("cuadrado", None).campos == {"nombres": "E, F, G, H"}
    # Al cambiar de forma se conservan los suyos, que usan otros elementos.
    assert r.propuesta("triangulo_lados", 0).campos == {"nombres": "A, B, C"}
    assert r.propuesta("cuadrado", 0).campos == {"nombres": "A, B, C, E"}


# Datos y marcas no válidos

@pytest.mark.parametrize(("forma", "campos", "campo", "texto"), [
    ("triangulo_lados", {"a": "2", "b": "3", "c": "7"}, GENERAL, "2 + 3 no es mayor que 7"),
    ("triangulo_lados", {"a": "0", "b": "", "c": "1"}, "a", "debe ser mayor que 0"),
    ("triangulo_lados", {"a": "0", "b": "", "c": "1"}, "b", "Falta escribir un valor"),
    ("triangulo_lados", {"a": "3", "b": "4", "c": "6", "rectos": "C"}, "rectos", "no es recto"),
    ("triangulo_lados", {"a": "3", "b": "4", "c": "5", "iguales_1": "AX"}, "iguales_1",
     "No hay ningún lado «AX». Los lados son: AB, BC, CA"),
    ("cuadrado", {"lado": "1", "iguales_1": "AB", "iguales_2": "todos"}, "iguales_2",
     "dos marcas"),
    ("cuadrado", {"lado": "1", "nombres": "ABC"}, GENERAL, "3 nombres para 4 vértices"),
    ("regular_lado", {"lado": "1", "cuantos": "5,5"}, "cuantos", "número entero"),
    ("altura", {"desde": "5; 0", "p": "0; 0", "q": "1; 0"}, GENERAL, "la altura mide 0"),
    ("altura", {"desde": "5; 0", "p": "0; 0", "q": "0; 0"}, GENERAL, "deben ser distintos"),
    ("punto", {"x": "0", "y": "0", "nombre": "2"}, "nombre", "use una letra"),
    ("circulo", {"radio": "1", "trama": "lunares"}, "trama", "opción desconocida"),
])
def test_datos_no_validos(forma: str, campos: dict[str, str], campo: str, texto: str) -> None:
    assert texto in _errores(RecorridoFigura(PAGINA), forma, **campos)[campo]


def test_dos_soluciones() -> None:
    r, datos = RecorridoFigura(PAGINA), {"a": "3", "b": "4", "angulo_a": "30"}
    with pytest.raises(DosSoluciones) as error:
        _guardar(r, "triangulo_lla", **datos)
    assert len(error.value.opciones) == 2 and not r.elementos
    agudo, obtuso = (
        _guardar(RecorridoFigura(PAGINA), "triangulo_lla", **datos, solucion=s) for s in "12")
    assert agudo != obtuso
    assert "solo hay un triángulo" in _errores(
        r, "triangulo_lla", a="5", b="4", angulo_a="30", solucion="2")["solucion"]


# Pasos

def test_pasos(r: RecorridoFigura) -> None:
    assert r.titulo() == "Paso 1 de 3. Plano" and not r.puede_volver
    r.plano = DatosPlano(real=True, mm_por_unidad="0")
    assert "mayor que 0" in r.avanzar()[ESCALA]
    r.plano = DatosPlano(real=True, mm_por_unidad="100")
    assert r.avanzar() == {} and r.paso is Paso.ELEMENTOS
    assert "Use como mucho" in r.avanzar()[GENERAL]
    r.volver()
    r.plano = DatosPlano(real=True, mm_por_unidad="20")
    assert r.avanzar() == {} and r.avanzar() == {} and r.ultimo
    assert r.terminada.dibujo.escala.mm_por_unidad_x == pytest.approx(20)


def test_sin_elementos_no_se_avanza() -> None:
    r = RecorridoFigura(PAGINA)
    r.avanzar()
    assert "ningún elemento" in r.avanzar()[GENERAL] and not r.empezado


# Proyecto e impresión

def _estado(r: RecorridoFigura) -> EstadoFigura:
    return EstadoFigura(
        tuple(r.elementos), DatosPlano(True, True, "12,5"), PAGINA, Tabla.CATALAN,
        frozenset({(3, 4)}), frozenset({(0, 0), (10, 11)}))


def test_proyecto_version_7(r: RecorridoFigura, tmp_path: Path) -> None:
    ruta, estado = tmp_path / "figura.imabraille", _estado(r)
    guardar_proyecto(estado, ruta)
    with zipfile.ZipFile(ruta) as archivo:
        assert archivo.namelist() == ["proyecto.json"]
        assert json.loads(archivo.read("proyecto.json"))["version"] == 7
    abierto = abrir_proyecto(ruta)
    assert abierto == estado
    original, repetida = terminar_figura(estado).dibujo, terminar_figura(abierto).dibujo
    assert np.array_equal(original.malla.matriz, repetida.malla.matriz)
    assert original.malla.contar() > 0


@pytest.mark.parametrize("cambio", [
    {"elementos": []},
    {"elementos": [{"forma": "estrella", "campos": {}}]},
    {"elementos": [{"forma": "punto", "campos": {"z": "1"}}]},
    {"elementos": [{"forma": "segmento", "campos": {"inicio": "A", "fin": "B"}}]},
    {"plano": {"ejes": True, "real": True, "mm_por_unidad": "x"}},
    {"anadidos": [[100000, 0]]},
])
def test_proyecto_danado(r: RecorridoFigura, tmp_path: Path, cambio: dict) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(_estado(r), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        contenido = json.loads(archivo.read("proyecto.json"))
    contenido["estado"] |= cambio
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("proyecto.json", json.dumps(contenido))
    with pytest.raises(ProyectoNoValido, match="datos no válidos"):
        abrir_proyecto(ruta)


def test_de_los_pasos_a_la_impresora(r: RecorridoFigura) -> None:
    assert r.avanzar() == {} and r.avanzar() == {}
    dibujo = r.terminada.dibujo
    paginas = componer_figura(dibujo, r.tabla)
    trabajo = decodificar(generar_documento(paginas, PAGINA))
    assert len(trabajo.paginas) == len(paginas) > 1
    assert np.array_equal(
        trabajo.a_paginas(PAGINA)[-1].malla.matriz, dibujo.malla.matriz)
    assert [(c.clave, c.nombre) for c in dibujo.claves] == list(zip("abcde", "ABCDO"))


def test_editar_puntos_no_cambia_el_dibujo(r: RecorridoFigura) -> None:
    sin_editar = replace(_estado(r), borrados=frozenset(), anadidos=frozenset())
    assert np.array_equal(
        terminar_figura(_estado(r)).dibujo.malla.matriz,
        terminar_figura(sin_editar).dibujo.malla.matriz)
