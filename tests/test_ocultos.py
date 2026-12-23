"""Lo oculto en la versión del alumno: gráficas, figuras, solucionario y proyecto versión 14."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import comprobar_documento
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha, MaterialArchivo, Version
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion, DatosRegion
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.modelo import Estilo, Ocultos
from imabraille.nucleo.funciones.regiones import TipoRegion
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura, terminar_figura
from imabraille.nucleo.hojas.ajustes import AjustesHojas
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import abrir_proyecto, guardar_proyecto
from imabraille.nucleo.regiones.modelo import Trama

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
TRIANGULO = DatosElemento("poligono", {"vertices": "A = 0; 0\nB = 6; 0\nC = 2; 5"})
ALTURA = DatosElemento("segmento", {"inicio": "C", "fin": "H = 2; 0"}, oculto=True)
FIGURA = EstadoFigura((TRIANGULO, ALTURA), DatosPlano(), PAGINA, Tabla.ESPANOL)
PARABOLA = DatosFuncion((DatosTramo("cuadratica"),), oculta=True)
RECTA = DatosFuncion((DatosTramo("lineal", {"n": "2"}),), Estilo.DISCONTINUA)
GRAFICA = EstadoGrafica(
    (PARABOLA, RECTA), (DatosRegion(TipoRegion.ENTRE, 0, Trama.DISPERSO, 1, "-1", "2"),), PAGINA,
    DatosVentana("-4", "4", "-2", "10", "1", "2"), OpcionesGrafica(), Tabla.ESPANOL)


def _paginas(tmp_path: Path, estado, version: Version):
    ruta = tmp_path / "m.imabraille"
    guardar_proyecto(estado, ruta)
    hojas = componer(
        Ficha(Cabecera("Ficha"), (Ejercicio("Completa.", MaterialArchivo(ruta)),), PAGINA), version)
    comprobar_documento(hojas, PAGINA)
    return " ".join(" ".join(h.tinta) for h in hojas[:-1]), hojas[-1]


def test_figura_incompleta() -> None:
    entera, alumno, solucion = (terminar_figura(FIGURA, o).dibujo for o in Ocultos)
    sin_altura = terminar_figura(replace(FIGURA, elementos=(TRIANGULO,))).dibujo
    assert np.array_equal(alumno.malla.matriz, sin_altura.malla.matriz)
    assert entera.figura.elementos[1].estilo is Estilo.CONTINUA
    assert solucion.figura.elementos[1].estilo is Estilo.DISCONTINUA
    assert alumno.malla.contar() < solucion.malla.contar() < entera.malla.contar()
    # Las claves de lo que ve el alumno son las mismas en el solucionario.
    assert solucion.claves[:3] == alumno.claves and solucion.claves[3].nombre == "H"


def test_lo_oculto_no_cambia_la_escala() -> None:
    lejos = DatosElemento("segmento", {"inicio": "A", "fin": "D = 0; 20"}, oculto=True)
    estado = replace(FIGURA, elementos=(TRIANGULO, lejos))
    alumno, solucion = (
        terminar_figura(estado, o).dibujo for o in (Ocultos.SIN_DIBUJAR, Ocultos.DESTACADOS))
    assert alumno.escala == solucion.escala


def test_claves_iguales_aunque_lo_oculto_este_antes() -> None:
    punto = DatosElemento("punto", {"nombre": "P", "x": "3", "y": "2"}, oculto=True)
    estado = replace(FIGURA, elementos=(punto, TRIANGULO))
    alumno, solucion = (
        terminar_figura(estado, o).dibujo for o in (Ocultos.SIN_DIBUJAR, Ocultos.DESTACADOS))
    assert [c.clave for c in alumno.claves] == ["a", "b", "c"]
    assert solucion.claves[:3] == alumno.claves


def test_figura_toda_oculta() -> None:
    estado = replace(FIGURA, elementos=(replace(TRIANGULO, oculto=True),))
    assert terminar_figura(estado, Ocultos.SIN_DIBUJAR).dibujo.malla.contar() == 0
    ejes = replace(estado, plano=DatosPlano(ejes=True))
    assert terminar_figura(ejes, Ocultos.SIN_DIBUJAR).dibujo.malla.contar() > 0


def test_estilo_propio_si_nadie_mas_lo_usa_o_si_no_queda_ninguno() -> None:
    def estilo(oculto: str, *visibles: str) -> Estilo:
        segmentos = [
            DatosElemento(
                "segmento", {"inicio": f"0; {i}", "fin": f"5; {i}", "estilo": e}, oculto=i == 0)
            for i, e in enumerate((oculto, *visibles))]
        dibujo = terminar_figura(replace(FIGURA, elementos=tuple(segmentos)), Ocultos.DESTACADOS)
        return dibujo.dibujo.figura.elementos[-1].estilo

    assert estilo("punteada", "continua") is Estilo.PUNTEADA
    assert estilo("continua", "continua", "discontinua") is Estilo.PUNTEADA
    assert estilo("punteada", "continua", "discontinua", "punteada") is Estilo.PUNTEADA


def test_grafica_con_una_funcion_oculta() -> None:
    entera, alumno, solucion = (terminar(GRAFICA, ocultos=o).grafica for o in Ocultos)
    assert np.array_equal(entera.malla.matriz, solucion.malla.matriz)  # ya tenían estilos distintos
    # Conserva su letra, y la región que necesita la parábola no está.
    assert [c.texto for c in alumno.claves] == ["b"] and not alumno.regiones
    assert alumno.escala == solucion.escala and len(alumno.curva) == 1
    assert not alumno.cortes and solucion.cortes


def test_unica_funcion_oculta_deja_los_ejes() -> None:
    estado = replace(GRAFICA, funciones=(PARABOLA,), regiones=())
    alumno = terminar(estado, ocultos=Ocultos.SIN_DIBUJAR).grafica
    assert all(e.eje for e in alumno.origen.elementos) and not alumno.puntos


def test_geometria_sobre_una_grafica() -> None:
    recta = DatosElemento("segmento", {"inicio": "A = 0; 0", "fin": "B = 2; 4"})
    estado = replace(
        GRAFICA, funciones=(PARABOLA,), regiones=(), elementos=(recta, replace(ALTURA, campos={
            "inicio": "A", "fin": "C = 3; 0"})))
    solucion = terminar(estado, ocultos=Ocultos.DESTACADOS)
    curva, = solucion.grafica.modelo.curvas
    visible, oculto = solucion.encima.figura.elementos
    # La curva y el elemento ocultos se distinguen del segmento que ve el alumno.
    assert visible.estilo is Estilo.CONTINUA
    assert Estilo.CONTINUA not in (curva.estilo, oculto.estilo)
    todo = replace(estado, elementos=(replace(recta, oculto=True),))
    assert terminar(todo, ocultos=Ocultos.SIN_DIBUJAR).encima is None


def test_versiones_de_la_ficha(tmp_path: Path) -> None:
    texto, dibujo = _paginas(tmp_path, FIGURA, Version.ALUMNO)
    assert "a: vértice A" in texto and "H" not in texto.replace("Ficha", "")
    solucion, completo = _paginas(tmp_path, FIGURA, Version.SOLUCIONARIO)
    assert "No está en la versión del alumno: segmento CH, con línea" in solucion
    assert completo.malla.contar() > dibujo.malla.contar()
    texto, _ = _paginas(tmp_path, GRAFICA, Version.ALUMNO)
    assert "discontinua" in texto and "función a" not in texto and "versión del alumno" not in texto
    solucion, _ = _paginas(tmp_path, GRAFICA, Version.SOLUCIONARIO)
    assert "versión del alumno: la curva a, con línea continua" in solucion


def _contenido(ruta: Path) -> dict:
    with zipfile.ZipFile(ruta) as archivo:
        return json.loads(archivo.read("proyecto.json"))


@pytest.mark.parametrize(("estado", "base"), [
    (FIGURA, 7), (GRAFICA, 4), (replace(GRAFICA, funciones=(PARABOLA,), regiones=()), 4),
    (replace(FIGURA, hojas=AjustesHojas(180, 200, filas=1, columnas=2)), 7),
])
def test_proyecto_version_14(tmp_path: Path, estado, base: int) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(estado, ruta)
    contenido = _contenido(ruta)
    assert (contenido["version"], contenido["version_base"]) == (14, base)
    assert abrir_proyecto(ruta) == estado


def test_sin_nada_oculto_la_version_no_cambia(tmp_path: Path) -> None:
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(replace(FIGURA, elementos=(TRIANGULO,)), ruta)
    contenido = _contenido(ruta)
    assert contenido["version"] == 7 and "oculto" not in contenido["estado"]["elementos"][0]
