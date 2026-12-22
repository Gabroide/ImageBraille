"""Importación de GeoGebra con archivos mínimos: elementos, funciones, avisos, proyecto y lote."""

import os
import zipfile
from pathlib import Path

import numpy as np
import pytest

from imabraille.gui.geometria.recorrido_figura import RecorridoFigura
from imabraille.gui.graficas.recorrido import Paso
from imabraille.gui.graficas.recorrido_importado import RecorridoImportado
from imabraille.impresion.decodificador import decodificar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.definicion import DatosLimite, ErrorDatos, texto_tramo
from imabraille.nucleo.funciones.estado import terminar
from imabraille.nucleo.funciones.estudio_grafica import estudiar_grafica
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.tinta import dibujar_tinta
from imabraille.nucleo.geometria.definicion import construir_elementos
from imabraille.nucleo.geometria.estado import terminar_figura
from imabraille.nucleo.geometria.filas import textos_elementos
from imabraille.nucleo.importacion.geogebra import ImportacionGeogebra, importar_geogebra
from imabraille.nucleo.importacion.geogebra_paginas import paginas_de
from imabraille.nucleo.importacion.geogebra_xml import MAX_XML
from imabraille.nucleo.importacion.modelo import ErrorImportacion
from imabraille.nucleo.lotes import Lote, OpcionesLote, buscar_archivos, ejecutar
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import abrir_proyecto, guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
VISTA = """<euclidianView><size width="800" height="600"/>
<coordSystem xZero="400" yZero="300" scale="50" yscale="50"/>
<axis id="0" show="{ejes}"/></euclidianView>"""


def _ggb(carpeta: Path, contenido: str, ejes: str = "true", vistas: str = "") -> Path:
    ruta = carpeta / "prueba.ggb"
    xml = (f'<?xml version="1.0" encoding="utf-8"?><geogebra format="5.0">'
           f'{VISTA.format(ejes=ejes)}{vistas}<construction>{contenido}</construction></geogebra>')
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("geogebra.xml", xml)
    return ruta


def _objeto(
    tipo: str, nombre: str, partes: str = "", visible: bool = True, rotulo: bool = False,
    ev: int = 0, linea: int = 0,
) -> str:
    si = {True: "true", False: "false"}
    return (f'<element type="{tipo}" label="{nombre}"><show object="{si[visible]}" '
            f'label="{si[rotulo]}" ev="{ev}"/><lineStyle thickness="5" type="{linea}"/>'
            f'{partes}</element>')


def _punto(nombre: str, x: float, y: float, **opciones: object) -> str:
    partes = f'<coords x="{2 * x}" y="{2 * y}" z="2"/>'  # homogéneas
    return _objeto("point", nombre, partes, **{"rotulo": True, **opciones})


def _comando(nombre: str, entradas: str, salidas: str) -> str:
    def valores(textos: str) -> str:
        return " ".join(f'a{i}="{t}"' for i, t in enumerate(textos.split("|")))
    return f'<command name="{nombre}"><input {valores(entradas)}/><output {valores(salidas)}/></command>'


def _funcion(nombre: str, texto: str, **opciones: object) -> str:
    escrito = texto.replace("<", "&lt;").replace('"', "&quot;")
    return f'<expression label="{nombre}" exp="{escrito}"/>' + _objeto(
        "function", nombre, **opciones)


def _texto(nombre: str, expresion: str, partes: str) -> str:
    escrita = expresion.replace('"', "&quot;")
    return f'<expression label="{nombre}" exp="{escrita}"/>' + _objeto("text", nombre, partes)


def _filas(importacion: ImportacionGeogebra) -> list[str]:
    return textos_elementos(construir_elementos(importacion.elementos), Escritura.SIGNOS)


def _formulas(importacion: ImportacionGeogebra) -> list[list[str]]:
    return [
        [texto_tramo(n, t.construir(), Escritura.SIGNOS) for n, t in enumerate(f.tramos, 1)]
        for f in importacion.funciones]


ABC = _punto("A", 0, 0) + _punto("B", 4, 0) + _punto("C", 0, 3)
TRIANGULO = ABC + _comando("Polygon", "A|B|C", "t1|c|a|b") + _objeto("polygon", "t1")


# Geometría

def test_triangulo_con_un_segmento_oculto(tmp_path: Path) -> None:
    lados = "".join(_objeto("segment", s) for s in "cab")
    oculto = _comando("Segment", "A|B", "s") + _objeto("segment", "s", visible=False)
    importacion = importar_geogebra(_ggb(tmp_path, TRIANGULO + lados + oculto))
    assert _filas(importacion) == [
        "Punto A: x 0, y 0", "Punto B: x 4, y 0", "Punto C: x 0, y 3",
        "Triángulo ABC: lados 5, 3 y 4; rectángulo en A"]
    assert importacion.avisos == () and importacion.funciones == ()


def test_un_lado_oculto_no_se_dibuja(tmp_path: Path) -> None:
    lados = _objeto("segment", "c") + _objeto("segment", "a", visible=False) + _objeto("segment", "b")
    filas = _filas(importar_geogebra(_ggb(tmp_path, TRIANGULO + lados)))
    assert filas[3:] == ["Segmento AB: longitud 4", "Segmento CA: longitud 3"]


def test_circunferencia_por_centro_y_radio(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(
        tmp_path, _punto("M", 1, 2) + _comando("Circle", "M|3", "k") + _objeto(
            "conic", "k", '<matrix A0="1" A1="1" A2="-4" A3="0" A4="-1" A5="-2"/>')))
    assert _filas(importacion)[1] == "Circunferencia de centro M: radio 3"


@pytest.mark.parametrize(("matriz", "fila"), [
    ((4, 9, -36, 0, 0, 0), "Elipse: centro en x 0, y 0; semiejes 3 y 2"),
    ((0, 1, 0, 0, -2, 0), "Parábola: vértice en x 0, y 0; distancia al foco 1; giro 0 grados"),
    ((1, 0, 1, 0, -1, -2), "Parábola: vértice en x 1, y 0; distancia al foco 1; giro 90 grados"),
    ((4, -9, -36, 0, 0, 0), "Hipérbola: centro en x 0, y 0; semiejes 3 y 2"),
    ((-9, 4, -36, 0, 0, 0), "Hipérbola: centro en x 0, y 0; semiejes 3 y 2; giro 90 grados"),
])
def test_conicas(tmp_path: Path, matriz: tuple[int, ...], fila: str) -> None:
    partes = " ".join(f'A{i}="{n}"' for i, n in enumerate(matriz))
    importacion = importar_geogebra(_ggb(tmp_path, _objeto("conic", "c", f"<matrix {partes}/>")))
    assert _filas(importacion) == [fila]
    assert terminar_figura(importacion.figura(PAGINA, Tabla.ESPANOL)).dibujo.malla.contar() > 40


def test_recta_recortada_a_la_ventana(tmp_path: Path) -> None:
    recta = _comando("Line", "A|B", "r") + _objeto("line", "r", '<coords x="1" y="-1" z="0"/>')
    importacion = importar_geogebra(_ggb(
        tmp_path, _punto("A", 0, 0) + _punto("B", 1, 1) + recta))
    assert _filas(importacion)[2] == "Recta AB: por A y por B"
    dibujo = terminar_figura(importacion.figura(PAGINA, Tabla.ESPANOL)).dibujo
    v, escala = dibujo.escala.ventana, dibujo.escala
    assert v.x_min <= -8 and v.x_max >= 8 and v.y_min <= -6 and v.y_max >= 6
    esquinas = escala.a_mm(np.array([v.x_min, v.x_max]), np.array([v.x_min, v.x_max]))
    assert np.allclose(np.sort(dibujo.trazos[2][0].mm, axis=0), np.sort(esquinas, axis=0))


def test_lo_que_sale_de_la_ventana_se_recorta(tmp_path: Path) -> None:
    lejos = _punto("L", 100, 0) + _comando("Segment", "A|L", "s") + _objeto("segment", "s")
    dibujo = terminar_figura(importar_geogebra(
        _ggb(tmp_path, _punto("A", 0, 0) + lejos)).figura(PAGINA, Tabla.ESPANOL)).dibujo
    assert "Fuera de la ventana, no se dibujan: L." in dibujo.avisos
    borde = dibujo.malla.columnas - 1
    assert np.count_nonzero(dibujo.malla.matriz[:, borde]) == 1  # el final del eje


def test_angulo_recto_con_su_marca(tmp_path: Path) -> None:
    angulo = _comando("Angle", "B|A|C", "α") + _objeto(
        "angle", "α", '<value val="1.5707963267948966"/>')
    importacion = importar_geogebra(_ggb(tmp_path, ABC + angulo))
    assert _filas(importacion)[3] == "Ángulo BAC: 90 grados"
    (elemento,) = construir_elementos(importacion.elementos)[3:]
    assert elemento.recto


def test_semirrecta_vector_y_arcos(tmp_path: Path) -> None:
    contenido = (
        ABC + _comando("Ray", "A|C", "r") + _objeto("ray", "r", '<coords x="-3" y="0" z="0"/>')
        + _comando("Vector", "A|B", "u") + _objeto("vector", "u", '<coords x="4" y="0" z="0"/>', linea=10)
        + _comando("Semicircle", "A|B", "d") + _objeto("conicpart", "d")
        + _comando("CircleSector", "A|B|C", "e") + _objeto("conicpart", "e")
        + _comando("CircumcircleArc", "B|C|A", "g") + _objeto("conicpart", "g"))
    assert _filas(importar_geogebra(_ggb(tmp_path, contenido)))[3:] == [
        "Semirrecta AC: por A y por C", "Vector AB: longitud 4; línea discontinua",
        "Arco 1: centro en x 2, y 0; radio 2; de 0 a 180 grados",
        "Sector de centro A: radio 4; de 0 a 90 grados",
        "Arco 2: centro en x 2, y 1,5; radio 2,5; de -36,87 a 216,87 grados"]


# Funciones

def test_funcion_discontinua(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, _funcion("f", "f(x) = x²", linea=15)))
    assert _formulas(importacion) == [["Tramo 1: f(x) = x²"]]
    assert importacion.funciones[0].estilo is Estilo.DISCONTINUA


def test_si_en_dos_tramos(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, _funcion("f", "f(x) = If(x < 0, x², x + 1)")))
    uno, otro = importacion.funciones[0].tramos
    assert (uno.inferior, uno.superior) == (DatosLimite(), DatosLimite(False, "0", False))
    assert (otro.inferior, otro.superior) == (DatosLimite(False, "0", True), DatosLimite())
    assert _formulas(importacion) == [
        ["Tramo 1: f(x) = x², si x < 0", "Tramo 2: f(x) = x + 1, si x ≥ 0"]]


@pytest.mark.parametrize(("texto", "formulas"), [
    ("f(x) = If(0 ≤ x ≤ 2, a x, x > 3, 1)", ["f(x) = 5x/2, si 0 ≤ x ≤ 2", "f(x) = 1, si x > 3"]),
    ("f(x) = If(x ≤ -1, 1, If(x < 1, 2, 3))",
     ["f(x) = 1, si x ≤ -1", "f(x) = 2, si -1 < x < 1", "f(x) = 3, si x ≥ 1"]),
    ("f(x) = If(x ≠ 0, 1 / x)", ["f(x) = 1/x, si x < 0", "f(x) = 1/x, si x > 0"]),
    ("f(t) = t^(2) + a_{1}", ["f(x) = x² + 3"]),
    ("f(x) = g(x + 1)", ["f(x) = 2x + 2"]),
])
def test_expresiones(tmp_path: Path, texto: str, formulas: list[str]) -> None:
    numeros = "".join(
        _objeto("numeric", n, f'<value val="{v}"/>', visible=False)
        for n, v in (("a", 2.5), ("a_{1}", 3)))
    importacion = importar_geogebra(_ggb(
        tmp_path, numeros + _funcion("g", "g(x) = 2x", visible=False) + _funcion("f", texto)))
    assert [f.partition(": ")[2] for f in _formulas(importacion)[0]] == formulas


def test_funciones_que_no_se_admiten(tmp_path: Path) -> None:
    contenido = "".join(
        _funcion(n, f"{n}(x) = {e}") for n, e in (
            ("f", "x"), ("g", "asin(x)"), ("h", "2x"), ("p", "3x"), ("q", "4x")))
    derivada = _comando("Derivative", "f", "d") + _objeto("function", "d")
    importacion = importar_geogebra(_ggb(tmp_path, contenido + derivada))
    assert [f.estilo for f in importacion.funciones] == list(Estilo)
    assert importacion.avisos == (
        "No se importa la función g: No se reconoce el nombre «asin».",
        "No se importa la función q: una gráfica lleva 3 como máximo.",
        "Se ha cambiado el estilo de línea de alguna función: cada una debe llevar uno distinto.",
        "No se importan, por no tener equivalente: resultado de Derivative d.")


# Rótulos, controles y vistas

def test_textos_como_rotulos(tmp_path: Path) -> None:
    contenido = (
        _objeto("numeric", "n", '<value val="1.23456"/>', visible=False)
        + _texto("t1", '"Altura"', '<startPoint x="2" y="3" z="1"/>')
        + _texto("t2", '"n = " + n + " cm"', '<absoluteScreenLocation x="450" y="250"/>')
        + _texto("t3", r'"\frac{1}{2}"', '<isLaTeX val="true"/>'))
    importacion = importar_geogebra(_ggb(tmp_path, contenido))
    assert _filas(importacion) == ["Rótulo Altura: x 2, y 3", "Rótulo n = 1,23 cm: x 1, y 1"]
    assert importacion.avisos == ("No se importan, por no tener equivalente: texto t3.",)
    dibujo = terminar_figura(importacion.figura(PAGINA, Tabla.ESPANOL)).dibujo
    assert [(c.clave, c.nombre) for c in dibujo.claves] == [("a", "Altura"), ("b", "n = 1,23 cm")]


def test_deslizador_y_controles_avisados(tmp_path: Path) -> None:
    deslizador = _objeto("numeric", "a", '<value val="2.5"/><slider min="0" max="5"/>')
    contenido = deslizador + _objeto("textfield", "c") + _objeto("surfacecartesian3d", "s")
    importacion = importar_geogebra(_ggb(tmp_path, contenido + _funcion("f", "f(x) = a x")))
    assert importacion.avisos == (
        "Deslizador a: se usa su valor actual, 2,5.",
        "No se importan, por no tener equivalente: campo de entrada c, objeto 3D s.")


def test_casilla_que_oculta(tmp_path: Path) -> None:
    casilla = _objeto("boolean", "b", '<value val="false"/>', visible=False)
    condicion = '<condition showObject="{}"/><coords x="1" y="1" z="1"/>'
    contenido = casilla + _objeto("point", "A", condicion.format("b")) + _objeto(
        "point", "B", condicion.format("¬b"), rotulo=True)
    assert _filas(importar_geogebra(_ggb(tmp_path, contenido))) == ["Punto B: x 1, y 1"]


def test_segunda_vista(tmp_path: Path) -> None:
    otra = ('<euclidianView><viewNumber viewNo="2"/><size width="200" height="200"/>'
            '<coordSystem xZero="0" yZero="200" scale="20" yscale="40"/></euclidianView>')
    contenido = _punto("A", 1, 1, ev=3) + _punto("B", 2, 2, ev=2) + _punto("C", 3, 3, ev=3)
    importacion = importar_geogebra(_ggb(tmp_path, contenido + _punto("D", 4, 4), vistas=otra))
    assert [e.campos["nombre"] for e in importacion.elementos] == ["A", "B", "C"]
    v = importacion.ventana
    assert (v.x_min, v.x_max, v.y_min, v.y_max) == ("0", "10", "0", "5")
    assert not importacion.ejes and not importacion.misma_escala
    assert importacion.avisos == (
        "Se importa la vista gráfica 2 de GeoGebra. Solo están en la otra: D.",)


# Mezcla, proyecto y lote

def test_mezcla_en_los_mismos_ejes(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, TRIANGULO + _funcion("f", "f(x) = -x")))
    estado = importacion.grafica(PAGINA, Tabla.ESPANOL, importacion.ventana)
    terminada = terminar(estado)
    encima, grafica = terminada.encima, terminada.grafica
    assert encima.escala == grafica.escala
    assert grafica.escala.mm_por_unidad_x == pytest.approx(grafica.escala.mm_por_unidad_y)
    fila, columna = grafica.escala.a_punto(4, 0, grafica.malla)
    assert grafica.malla.matriz[fila - 1:fila + 2, columna - 1:columna + 2].all()  # el punto B
    ruta = tmp_path / "mezcla.imabraille"
    guardar_proyecto(estado, ruta)
    assert abrir_proyecto(ruta) == estado
    paginas, _ = paginas_de(importacion, PAGINA, Tabla.ESPANOL)
    assert "Triángulo ABC" in [b.texto for b in paginas[0].bloques]
    assert np.array_equal(paginas[-1].malla.matriz, grafica.malla.matriz)
    assert dibujar_tinta(grafica, encima=encima) != dibujar_tinta(grafica)


def test_asistente_de_graficas(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, TRIANGULO + _funcion("f", "f(x) = -x")))
    r = RecorridoImportado(importacion, PAGINA, Escritura.SIGNOS)
    assert r.titulo() == "Paso 3 de 7. Funciones" and r.empezado
    r.avanzar()
    grafica = r.grafica()
    r.poner_estudio(grafica, estudiar_grafica(grafica, PAGINA))
    assert r.avanzar() == {} and r.paso is Paso.REGIONES
    assert r.avanzar() == {} and r.titulo() == "Paso 6 de 7. Geometría"
    with pytest.raises(ErrorDatos):  # el triángulo usa el punto A
        r.geometria.eliminar(0)
    r.geometria.eliminar(3)
    assert len(r.elementos()) == 3
    assert r.avanzar() == {} and r.ultimo
    r.volver()
    assert r.paso is Paso.GEOMETRIA
    r.volver()
    assert r.paso is Paso.REGIONES


def test_asistente_de_graficas_sin_geometria(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, _funcion("f", "f(x) = -x")))
    r = RecorridoImportado(importacion, PAGINA, Escritura.SIGNOS)
    assert r.titulo() == "Paso 3 de 6. Funciones" and r.elementos() == ()


def test_asistente_de_figuras(tmp_path: Path) -> None:
    importacion = importar_geogebra(_ggb(tmp_path, TRIANGULO))
    r = RecorridoFigura(PAGINA, Escritura.SIGNOS, importacion=importacion)
    assert r.titulo() == "Paso 2 de 3. Elementos" and len(r.textos()) == 4
    assert r.avanzar() == {}
    assert r.terminada.estado == importacion.figura(PAGINA, Tabla.ESPANOL)


def test_proyecto_de_una_figura_importada(tmp_path: Path) -> None:
    estado = importar_geogebra(_ggb(tmp_path, TRIANGULO)).figura(PAGINA, Tabla.CATALAN)
    ruta = tmp_path / "figura.imabraille"
    guardar_proyecto(estado, ruta)
    assert abrir_proyecto(ruta) == estado


def test_lote(tmp_path: Path) -> None:
    ruta = _ggb(tmp_path, TRIANGULO + _objeto("button", "z"))
    assert buscar_archivos(tmp_path) == (ruta,)
    opciones = OpcionesLote(PAGINA, "Dibujo")
    informe = ejecutar(Lote((ruta,), opciones, tmp_path / "s"), lambda _a: None, lambda: False)
    (resultado,) = informe.resultados
    assert not resultado.error and "botón z" in " ".join(resultado.avisos)
    assert decodificar(resultado.salida.read_bytes()).paginas


# Archivos no válidos

@pytest.mark.parametrize("datos", [b"", b"no es un zip"])
def test_archivo_danado(tmp_path: Path, datos: bytes) -> None:
    ruta = tmp_path / "malo.ggb"
    ruta.write_bytes(datos)
    with pytest.raises(ErrorImportacion, match="dañado"):
        importar_geogebra(ruta)


@pytest.mark.parametrize("codificacion", ["utf-8", "utf-16"])
def test_rechaza_dtd_y_entidades(tmp_path: Path, codificacion: str) -> None:
    ruta = tmp_path / "dtd.ggb"
    xml = (f'<?xml version="1.0" encoding="{codificacion}"?><!DOCTYPE g [<!ENTITY e SYSTEM '
           '"file:///c:/x">]><geogebra>&e;</geogebra>')
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("geogebra.xml", xml.encode(codificacion))
    with pytest.raises(ErrorImportacion, match="seguridad"):
        importar_geogebra(ruta)


def test_rechaza_un_xml_enorme(tmp_path: Path) -> None:
    ruta = tmp_path / "bomba.ggb"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr("geogebra.xml", b" " * (MAX_XML + 1))
    with pytest.raises(ErrorImportacion, match="demasiado grande"):
        importar_geogebra(ruta)


def test_sin_nada_que_importar(tmp_path: Path) -> None:
    with pytest.raises(ErrorImportacion, match="nada visible.*objeto 3D s"):
        importar_geogebra(_ggb(tmp_path, _objeto("surfacecartesian3d", "s")))


# Archivos del usuario: solo se leen si lo pide, con IMABRAILLE_GGB=documentos/ggb

_REALES = os.environ.get("IMABRAILLE_GGB")


@pytest.mark.skipif(not _REALES, reason="sin IMABRAILLE_GGB")
@pytest.mark.parametrize("ruta", sorted(Path(_REALES).glob("*.ggb")) if _REALES else [None])
def test_archivos_reales(ruta: Path) -> None:
    """Se importa y se dibuja, o se explica que no tiene nada que importar."""
    try:
        importacion = importar_geogebra(ruta)
    except ErrorImportacion as error:
        assert "nada visible" in str(error)
        print(f"0 elementos, 0 funciones. {error}")
        return
    print(f"{len(importacion.elementos)} elementos, {len(importacion.funciones)} funciones")
    print("\n".join(importacion.avisos))
    assert paginas_de(importacion, PAGINA, Tabla.ESPANOL)[0]
