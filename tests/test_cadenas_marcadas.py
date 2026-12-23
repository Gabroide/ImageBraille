"""Los textos de la interfaz, la impresión y el núcleo están marcados para traducirse."""

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from herramientas.traducciones import leer, ruta_plantilla
from imabraille import i18n
from imabraille.impresion.exportadores import Formato
from imabraille.nucleo.ajustes_tinta import ModoTinta
from imabraille.nucleo.apariencia import COLORES, EstiloFoco, Tema
from imabraille.nucleo.aula.filas_registro import Periodo
from imabraille.nucleo.biblioteca.busqueda import Orden
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import Representacion
from imabraille.nucleo.estadistica.entrada import PrimeraLinea
from imabraille.nucleo.estadistica.estado import ModoIntervalos
from imabraille.nucleo.estadistica.graficos import TipoGrafico
from imabraille.nucleo.fichas.generacion import Versiones
from imabraille.nucleo.fichas.modelo import Version
from imabraille.nucleo.fichas.pautas import TipoPauta
from imabraille.nucleo.filtros import PREAJUSTES, Situacion
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.recorrido import TipoPaso
from imabraille.nucleo.funciones.textos import EN_PANTALLA
from imabraille.nucleo.funciones.tipos import TRIGONOMETRICAS
from imabraille.nucleo.geometria.formas import FORMAS
from imabraille.impresion.prueba_cmu import FORMULAS
from imabraille.nucleo.linea import Color, Orientacion
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.rotulos.modelo import Confianza

PAQUETE = Path(i18n.__file__).parent
# Textos que no son de la interfaz.
EXCEPCIONES = {
    "fuente_pantalla.py": {"Leyenda de "},  # como en `salida.py`
    "microcapsulado.py": {"Papel microcapsulado"},  # propiedad del PDF
    "panel_documento.py": {"…"},
    "salida.py": {"Leyenda de "},  # se imprime, en el idioma de las páginas
    "prueba_cmu.py": {*FORMULAS, "Fórmulas en CMU", "Las mismas en LaTeX"},
    "prueba_doble_cara.py": {"Página ", "Línea ", " de la página "},
    "prueba_mixta.py": {
        "Prueba de texto", "a b c d e f g h i j k l m n ñ o p q r s t u v w x y z",
        "Esta es la última página. Antes hay una página gráfica."},
    "tinta_pdf.py": {"Copia en tinta", "imagen original"},  # propiedades del PDF e imagen interna
}
# Del núcleo: nombres internos, expresiones regulares y lo que se imprime solo en castellano.
EXCEPCIONES_NUCLEO = {
    "apariencia.py": {"Atkinson Hyperlegible"},
    "conversion_documento.py": {"Figura "},
    "exportar.py": {  # metadatos con el nombre que fija la norma eBraille
        "eBraille 1.0", "Spanish grade1", "Spanish grade2", "Catalan grade1"},
    "formas.py": {"sí"},  # valor guardado de una casilla
    "docx.py": {r"heading (\d)", r"List \w+ (\d)"},
    "lotes.py": {"Leyenda de "},  # se imprime, como en `salida.py`
    "formula.py": {"<mo>&lt;</mo>", "<mo>&gt;</mo>"},
    "notacion.py": {"Con palabras"},
    "ocr.py": {'Add-WindowsCapability -Online -Name "Language.OCR~~~'},
    "operaciones.py": {"raíz"},
    "parrafos_pdf.py": {'.:;!?…»”")'},
    "parrafos_ocr.py": {".,:;-'()/ºª·°%¡!¿?«»\"“”‘’—–…", ".,;:!?¡¿«»\"“”()…"},
    "separacion.py": {", rama ", "la "},
    "tipos.py": {"a·x² + b·x + c", "a₀ + a₁x + … + aₙxⁿ"},
    "tramas.py": {"1 región sin nombre", " regiones sin nombre"},
}
# Enumeraciones que no se muestran: sus textos salen de otra parte.
INTERNAS = {
    "Alcance", "Apartado", "Clase", "ClaseEvento", "ClasePunto", "OrigenRegion", "Simetria",
    "SonidoEvento", "TipoDiscontinuidad", "VarianteBra"}
MARCAS = {"_", "N_", "ngettext", "pgettext"}
MARCAS_NUCLEO = {"M_", "MN_", "N_"}
METODOS = {"t", "nt"}  # de `Contenido`
SIN_MOSTRAR = {"anotar", "IndexError"}  # registro y errores de programación
ARCHIVOS = sorted((PAQUETE / "gui").rglob("*.py")) + sorted((PAQUETE / "impresion").glob("*.py"))
_SQL = re.compile(
    r"(SELECT|INSERT INTO|UPDATE|DELETE FROM|(CREATE|DROP)( VIRTUAL)? (TABLE|VIEW)|PRAGMA|BEGIN) ")
NUCLEO = sorted((PAQUETE / "nucleo").rglob("*.py"))


def _es_texto(cadena: str) -> bool:
    """Si tiene letras acentuadas, signos del castellano, un atajo o palabras separadas."""
    if cadena.strip() in ("«", "…"):  # solo el signo
        return False
    if _SQL.match(cadena):
        return False
    return bool(re.search(
        r"[áéíóúüñÁÉÍÓÚÑ¿¡«…]|&[^\W\d_]|^[A-Z][a-z]+:$|[^\W\d_]{2,}[:.,]? |[ .] ?[^\W\d_]{2,} ", cadena))


def _ignorados(nodo: ast.AST) -> Iterator[ast.AST]:
    """Partes del nodo que no son textos sin marcar: ya marcados, registro, docstrings y tipos."""
    if isinstance(nodo, ast.Call):
        if isinstance(nodo.func, ast.Name):
            marcado = nodo.func.id in MARCAS | MARCAS_NUCLEO | SIN_MOSTRAR
        else:
            marcado = isinstance(nodo.func, ast.Attribute) and nodo.func.attr in METODOS
        if marcado:
            yield from nodo.args
    elif isinstance(nodo, ast.ClassDef) and nodo.name in INTERNAS:
        yield from nodo.body
    elif isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef)):
        if ast.get_docstring(nodo) is not None:
            yield nodo.body[0]
        if isinstance(nodo, ast.FunctionDef) and nodo.returns is not None:
            yield nodo.returns
    elif isinstance(nodo, (ast.arg, ast.AnnAssign)) and nodo.annotation is not None:
        yield nodo.annotation


def sin_marcar(codigo: str) -> list[tuple[int, str]]:
    """Línea y texto de las cadenas que parecen de la interfaz y no se traducen."""
    arbol = ast.parse(codigo)
    ignorados = {
        id(hijo) for nodo in ast.walk(arbol) for parte in _ignorados(nodo)
        for hijo in ast.walk(parte)}
    return [
        (n.lineno, n.value) for n in ast.walk(arbol)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
        and id(n) not in ignorados and _es_texto(n.value)]


def test_detector() -> None:
    assert sin_marcar('wx.Button(p, label="Con&vertir")') == [(1, "Con&vertir")]
    assert sin_marcar('avisar(f"Quedan {n} puntos")') == [(1, "Quedan ")]
    assert sin_marcar('"""Título."""\navisar(_("Opción no válida"))\nanotar("Error al leer", e)') == []
    assert sin_marcar('base.execute("DELETE FROM alumnos WHERE id=?")') == []


@pytest.mark.parametrize("ruta", ARCHIVOS, ids=lambda ruta: f"{ruta.parent.name}/{ruta.name}")
def test_cadenas_marcadas(ruta: Path) -> None:
    permitidas = EXCEPCIONES.get(ruta.name, set())
    textos = sin_marcar(ruta.read_text(encoding="utf-8"))
    assert [(linea, texto) for linea, texto in textos if texto not in permitidas] == []


@pytest.mark.parametrize("ruta", NUCLEO, ids=lambda ruta: f"{ruta.parent.name}/{ruta.name}")
def test_cadenas_del_nucleo(ruta: Path) -> None:
    """El núcleo marca sus textos, pero no los traduce: no sabe el idioma de la interfaz."""
    permitidas = EXCEPCIONES_NUCLEO.get(ruta.name, set())
    codigo = ruta.read_text(encoding="utf-8")
    assert [(linea, texto) for linea, texto in sin_marcar(codigo) if texto not in permitidas] == []
    arbol = ast.parse(codigo)
    importados = {
        alias.name for n in ast.walk(arbol)
        if isinstance(n, ast.ImportFrom) and n.module == "imabraille.i18n" for alias in n.names}
    assert not importados & {"_", "ngettext", "pgettext", "interfaz", "traducir"}
    assert not [
        n.lineno for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in MARCAS_NUCLEO
        and any(isinstance(a, ast.JoinedStr) for a in n.args[:2])], "texto con datos ya puestos"


@pytest.mark.parametrize("ruta", ARCHIVOS, ids=lambda ruta: f"{ruta.parent.name}/{ruta.name}")
def test_uso_de_la_marca(ruta: Path) -> None:
    """`_` no se usa como variable donde se traduce, ni se marcan textos con datos ya puestos."""
    for funcion in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        if not isinstance(funcion, ast.FunctionDef):
            continue
        nodos = list(ast.walk(funcion))
        traduce = [
            n for n in nodos
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in MARCAS]
        variables = [
            n for n in nodos
            if isinstance(n, ast.Name) and n.id == "_" and isinstance(n.ctx, ast.Store)]
        assert not (traduce and variables), f"{funcion.name} usa _ como variable"
        assert not any(isinstance(a, ast.JoinedStr) for n in traduce for a in n.args), funcion.name


def test_nombres_visibles_en_la_plantilla() -> None:
    """Los nombres del núcleo que traduce la interfaz se extraen al catálogo."""
    valores = {
        e.value for clase in (
            ModoTinta, EstiloFoco, Tema, Situacion, EN_PANTALLA, Color, Orientacion, Trama, Confianza,
            TipoGrafico, PrimeraLinea, ModoIntervalos, TipoPaso, Estilo, Version, Versiones,
            TipoPauta, Orden, Periodo)
        for e in clase}
    nombres = {e.nombre for clase in (Formato, Tabla, Representacion) for e in clase}
    opciones = {
        o for f in FORMAS.values() for c in f.campos for o in c.opciones if not o.isdigit()}
    cadenas = {m.id for m in leer(ruta_plantilla(i18n.CARPETA))}
    assert valores | nombres | set(COLORES) | set(PREAJUSTES) <= cadenas
    assert opciones | set(TRIGONOMETRICAS) <= cadenas
