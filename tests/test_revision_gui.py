"""Revisión en la interfaz, sin ventanas: filas, recorrido, resúmenes, deshacer, tamaño y perfil."""

import json
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.gui.historial import HistorialPropuestas
from imabraille.gui.panel_revision import RecorridoHallazgos, punto_de, texto_hallazgo
from imabraille.gui.resumen_impresion import texto_resumen
from imabraille.nucleo.ampliacion import Ampliacion, ampliar
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.configuracion import (
    Configuracion, cargar_configuracion, guardar_configuracion,
)
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.legibilidad.acciones import Accion, TipoAccion
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.reglas import Hallazgo, Severidad, Zona, bordes
from imabraille.nucleo.legibilidad.resumen import Legibilidad, resumir, reunir
from imabraille.nucleo.lotes import Lote, OpcionesLote, ejecutar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import EstadoProyecto, Proyecto, abrir_proyecto, guardar_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)
MALLA = MallaPuntos(PAGINA)
INTERMEDIO = PERFILES["intermedio"]


def _hallazgo(
    zona: Zona, severidad: Severidad = Severidad.ERROR, mensaje: str = "Zona saturada de puntos"
) -> Hallazgo:
    return Hallazgo(severidad, zona, mensaje, Accion(TipoAccion.SIMPLIFICAR, "simplificar"))


def _imagen(ancho: int = 400, alto: int = 500) -> np.ndarray:
    """Un rectángulo que llega a los bordes de la imagen."""
    imagen = np.full((alto, ancho, 3), 255, np.uint8)
    cv2.rectangle(imagen, (1, 1), (ancho - 2, alto - 2), (0, 0, 0), 3)
    return imagen


# Filas.
def test_texto_de_cada_fila() -> None:
    zona = Zona(34, 16, 44, 26)
    assert texto_hallazgo(_hallazgo(zona), MALLA) == (
        "Error: zona saturada de puntos, fila 40 columna 22; propuesta: simplificar")
    toda = Zona(0, 0, MALLA.filas - 1, MALLA.columnas - 1)
    assert texto_hallazgo(_hallazgo(toda, Severidad.AVISO, "Hay 9 claves."), MALLA) == (
        "Aviso: hay 9 claves; propuesta: simplificar")


def test_el_cursor_va_a_un_punto_de_la_zona() -> None:
    malla = MALLA.con_puntos([(10, 10), (12, 19), (60, 60)])
    assert punto_de(_hallazgo(Zona(10, 10, 14, 20)), malla) == (12, 19)
    assert punto_de(_hallazgo(Zona(30, 30, 40, 40)), malla) == (35, 35)  # sin puntos, el centro
    assert punto_de(_hallazgo(Zona(0, 0, malla.filas - 1, malla.columnas - 1)), malla) is None


# Recorrido con F2.
def test_recorrido_circular() -> None:
    a, b, c = (_hallazgo(Zona(n, n, n, n)) for n in range(3))
    recorrido = RecorridoHallazgos((a, b, c))
    assert [recorrido.mover(1) for _ in range(4)] == [a, b, c, a]
    assert [recorrido.mover(-1) for _ in range(2)] == [c, b]
    assert RecorridoHallazgos((a, b, c)).mover(-1) is c
    assert RecorridoHallazgos().mover(1) is None


def test_el_recorrido_sigue_tras_corregir() -> None:
    a, b, c = (_hallazgo(Zona(n, n, n, n)) for n in range(3))
    recorrido = RecorridoHallazgos((a, b, c))
    recorrido.elegir(1)
    recorrido.poner((b, c))  # otro se ha corregido: sigue elegido el mismo
    assert recorrido.elegido is b and recorrido.posicion == 0
    recorrido.elegir(1)
    recorrido.poner((b,))  # corregido el último: no se elige otro sin anunciarlo
    assert recorrido.elegido is None and recorrido.mover(1) is b
    recorrido.poner((a, c))  # corregido el primero: sigue en su sitio
    assert recorrido.mover(1) is a
    recorrido.poner(())
    assert recorrido.elegido is None and recorrido.mover(1) is None


# Resúmenes.
def test_texto_del_resumen() -> None:
    assert Legibilidad(72, 1, 3).texto() == "Legibilidad 72: 1 error, 3 avisos"
    assert Legibilidad(98, 0, 0, 2).texto() == "Legibilidad 98: 2 sugerencias"
    assert Legibilidad(100).texto() == "Legibilidad 100: sin hallazgos"


def test_resumen_de_varias_paginas() -> None:
    texto = PaginaTexto(((1,),))
    assert resumir([texto], INTERMEDIO) is None
    borde = PaginaGrafica(MALLA.con_puntos((f, 0) for f in range(20, 40)))
    vacia = PaginaGrafica(MALLA)
    assert resumir([texto, vacia, borde], INTERMEDIO) == Legibilidad(85, 1)
    assert reunir([Legibilidad(85, 1), None, Legibilidad(90, 0, 2)]) == Legibilidad(85, 1, 2)


def test_linea_en_el_dialogo_de_imprimir() -> None:
    hoja = PaginaGrafica(MALLA.con_puntos([(3, 3)]))
    reparto = repartir([[hoja]], False)
    texto = texto_resumen(reparto, PAGINA, [], legibilidad=Legibilidad(72, 1, 3))
    assert texto.splitlines()[0] == "Legibilidad 72: 1 error, 3 avisos."
    assert "Legibilidad" not in texto_resumen(reparto, PAGINA, [])


def test_informe_de_lotes(tmp_path: Path) -> None:
    cv2.imencode(".png", _imagen())[1].tofile(str(tmp_path / "a.png"))
    (tmp_path / "b.txt").write_text("Hola.", encoding="utf-8")
    opciones = OpcionesLote(PAGINA, next(iter(PREAJUSTES)), perfil="experto")
    informe = ejecutar(
        Lote((tmp_path / "a.png", tmp_path / "b.txt"), opciones, tmp_path / "salida"),
        lambda _a: None, lambda: False)
    imagen, documento = informe.resultados
    assert imagen.legibilidad.errores == 1 and documento.legibilidad is None
    assert informe.legibilidad == imagen.legibilidad
    texto = informe.ruta.read_text(encoding="utf-8")
    assert texto.count("Legibilidad ") == 1 and "  Legibilidad 85: 1 error\n" in texto


# Deshacer.
def test_deshacer_en_su_orden() -> None:
    edicion, historial, deshechas = CapaEdicion(), HistorialPropuestas(), []
    assert not historial.deshacer(edicion)
    edicion.poner(1, 1)
    historial.anotar(edicion, lambda: deshechas.append("a"))
    historial.anotar(edicion, lambda: deshechas.append("b"))
    edicion.poner(2, 2)
    assert not historial.deshacer(edicion)  # antes, el punto
    edicion.deshacer()
    assert historial.deshacer(edicion) and historial.deshacer(edicion)
    assert deshechas == ["b", "a"] and not historial.deshacer(edicion)
    assert edicion.anadidos == {(1, 1)}


def test_deshacer_si_la_edicion_olvida_pasos() -> None:
    edicion, historial, deshechas = CapaEdicion(), HistorialPropuestas(), []
    edicion.poner(0, 0)
    historial.anotar(edicion, lambda: deshechas.append(1))
    for n in range(150):
        edicion.poner(1, n)
    while not historial.deshacer(edicion):
        edicion.deshacer()
    assert deshechas == [1] and not edicion.puede_deshacer


# Tamaño.
def test_reducir_aparta_del_borde() -> None:
    proceso = Proceso(_imagen(), PAGINA)
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    hallazgo, = bordes(resultado.malla, resultado.origen, INTERMEDIO)
    trazos = [linea.puntos for linea in resultado.conservadas]
    nueva = ampliar(None, hallazgo.accion.factor, trazos, proceso.ajustado, PAGINA)
    reducido = proceso.con_ampliacion(nueva)
    otro = reducido.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert otro.malla.contar() and bordes(otro.malla, otro.origen, INTERMEDIO) == []
    assert reducido.con_pagina(PAGINA).encaje == proceso.encaje  # otro papel, otra vez ajustado


def test_ampliar_solo_lo_que_cabe() -> None:
    imagen = np.full((500, 400, 3), 255, np.uint8)
    cv2.rectangle(imagen, (20, 30), (120, 130), (0, 0, 0), 3)
    proceso = Proceso(imagen, PAGINA)
    trazos = [np.array([(20, 30), (120, 130)])]
    doble = ampliar(None, 1.25, trazos, proceso.ajustado, PAGINA)
    assert doble == Ampliacion(1.25, 70, 80)
    maxima = ampliar(doble, 50, trazos, proceso.ajustado, PAGINA)
    assert 1.25 < maxima.factor < 50
    assert ampliar(maxima, 1.25, trazos, proceso.ajustado, PAGINA) is None
    assert ampliar(None, 1.25, [], proceso.ajustado, PAGINA) is None
    grande = proceso.con_ampliacion(maxima).ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert bordes(grande.malla, grande.origen, INTERMEDIO) == []


def test_proyecto_con_ampliacion(tmp_path: Path) -> None:
    datos, ruta = cv2.imencode(".png", _imagen())[1].tobytes(), tmp_path / "p.imabraille"
    estado = EstadoProyecto(
        "a.png", PAGINA, OpcionesPreproceso(), OpcionesFiltro(), {}, frozenset({(5, 5)}),
        frozenset(), ampliacion=Ampliacion(0.98, 200, 250))
    guardar_proyecto(Proyecto(datos, estado), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        assert json.loads(archivo.read("proyecto.json"))["version"] == 12
    abierto = abrir_proyecto(ruta)
    assert abierto.estado == estado
    proceso = abierto.crear_proceso()
    assert proceso.ampliacion == estado.ampliacion and proceso.encaje != proceso.ajustado


# Perfil.
def test_perfil_en_la_configuracion(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    guardar_configuracion(Configuracion(perfil="experto"), ruta)
    assert cargar_configuracion(ruta).perfil == "experto"
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["perfil"]  # como la guardaba la etapa anterior
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()
    with pytest.raises(ValueError):
        Configuracion(perfil="otro")
