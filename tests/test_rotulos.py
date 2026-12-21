"""Rótulos: agrupación, zona a fondo, claves, proceso con reconocedor falso, proyecto y leyenda."""

import json
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.gui.textos_rotulo import lugar, texto_rotulo
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.configuracion import Configuracion, cargar_configuracion, guardar_configuracion
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso, preprocesar
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import EstadoProyecto, Proyecto, abrir_proyecto, guardar_proyecto
from imabraille.nucleo.rotulos.agrupacion import Palabra, agrupar, combinar, poner_a_fondo
from imabraille.nucleo.rotulos.claves import asignar_claves, clave
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda
from imabraille.nucleo.rotulos.modelo import Confianza, Origen, Rectangulo, Rotulo
from imabraille.nucleo.rotulos.ocr import (
    ErrorOcr,
    ReconocedorWindows,
    girar,
    idiomas_instalados,
    idiomas_ofrecidos,
    posicion_idioma,
)
from imabraille.nucleo.trazado import ModoDeteccion

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)
ZONA = Rectangulo(200, 60, 100, 30)


def _palabra(texto: str, x: int, y: int = 0, ancho: int = 40, alto: int = 20) -> Palabra:
    return Palabra(texto, Rectangulo(x, y, ancho, alto))


def _rotulo(texto: str, x: int, y: int, alto: int = 20) -> Rotulo:
    return Rotulo.crear(texto, Rectangulo(x, y, 40, alto))


class _Falso:
    """Reconocedor que devuelve siempre las mismas palabras y cuenta las llamadas."""

    def __init__(self, *palabras: Palabra, error: str = "") -> None:
        self.palabras, self.error, self.llamadas = palabras, error, 0

    def reconocer(self, _imagen: np.ndarray) -> list[list[Palabra]]:
        self.llamadas += 1
        if self.error:
            raise ErrorOcr(self.error)
        return [list(self.palabras)]


def _dibujo() -> np.ndarray:
    """Una línea horizontal y, encima, trazos en el lugar del rótulo."""
    imagen = np.full((300, 500, 3), 255, np.uint8)
    cv2.line(imagen, (40, 200), (460, 200), (0, 0, 0), 5)
    cv2.line(imagen, (202, 75), (298, 75), (0, 0, 0), 5)
    return imagen


# Agrupación.
def test_agrupa_las_palabras_cercanas_y_separa_las_lejanas() -> None:
    # Altura 20: se unen con huecos de menos de 30 píxeles.
    rotulos = agrupar([[_palabra("Ebro", 69), _palabra("Río", 0), _palabra("Madrid", 139)]])
    assert [r.texto for r in rotulos] == ["Río Ebro", "Madrid"]
    assert rotulos[0].rectangulo == Rectangulo(0, 0, 109, 20)
    assert rotulos[0].origen is Origen.OCR


def test_no_une_lineas_distintas_y_descarta_signos_sueltos() -> None:
    rotulos = agrupar([[_palabra("-", 0), _palabra("A", 50)], [_palabra("5", 50, 25)], [_palabra("|", 0)]])
    assert [r.texto for r in rotulos] == ["A", "5"]


def test_confianza_estimada() -> None:
    casos = {"Madrid": Confianza.ALTA, "R10": Confianza.MEDIA, "a": Confianza.BAJA, "M|dr": Confianza.BAJA}
    for texto, esperada in casos.items():
        assert agrupar([[_palabra(texto, 0)]])[0].confianza is esperada
    assert agrupar([[_palabra("Madrid", 0, alto=12)]])[0].confianza is Confianza.MEDIA


def test_identificador_estable() -> None:
    primero, segundo = (agrupar([[_palabra("Ebro", 5)]])[0] for _ in range(2))
    assert primero.identificador == segundo.identificador
    corregido = primero.con_texto("Ebre")
    assert corregido.identificador == primero.identificador and corregido.origen is Origen.MANUAL
    assert _rotulo("Ebro", 6, 0).identificador != _rotulo("Ebro", 5, 0).identificador


def test_buscar_otra_vez_conserva_lo_del_usuario() -> None:
    ebro, duero, tajo = (
        agrupar([[_palabra(t, 0, y)]])[0] for t, y in (("Ebro", 0), ("Duero", 100), ("Tajo", 200)))
    previos = [ebro.con_texto("Río Ebro"), replace(duero, como_lineas=True), _rotulo("Mar", 300, 0)]
    juntos = combinar(previos, [ebro, duero, tajo])
    assert [r.texto for r in juntos] == ["Río Ebro", "Mar", "Duero", "Tajo"]
    assert [r.como_lineas for r in juntos] == [False, False, True, False]


def test_texto_vacio_y_zona_vacia_no_valen() -> None:
    with pytest.raises(ValueError):
        _rotulo("  ", 0, 0)
    with pytest.raises(ValueError):
        Rectangulo(0, 0, 0, 5)


# Zona a fondo.
def test_zona_ampliada_un_20_por_ciento() -> None:
    preproceso = preprocesar(np.zeros((200, 300), np.uint8), OpcionesPreproceso(0, False))
    marcado = replace(preproceso, bordes=np.full((200, 300), 255, np.uint8))
    bordes = poner_a_fondo(marcado, [Rectangulo(100, 50, 100, 20)]).bordes
    filas, columnas = np.nonzero(bordes == 0)
    assert (filas.min(), filas.max(), columnas.min(), columnas.max()) == (48, 71, 90, 209)
    assert marcado.bordes.all()  # no cambia el original


def test_se_rellena_con_lo_que_hay_alrededor() -> None:
    imagen = np.full((200, 300), 255, np.uint8)
    imagen[20:180, 20:150] = 0  # figura oscura con un rótulo claro dentro
    imagen[90:100, 60:100] = 255
    cv2.line(imagen, (200, 95), (240, 95), 0, 5)  # rótulo oscuro sobre fondo claro
    preproceso = preprocesar(imagen, OpcionesPreproceso(0, False))
    binaria = poner_a_fondo(
        preproceso, [Rectangulo(60, 90, 40, 10), Rectangulo(195, 85, 50, 20)]).binaria
    assert (binaria[21:179, 21:149] == 255).all()
    assert not binaria[:, 160:].any()


def test_zonas_en_el_borde_fuera_y_del_tamano_de_la_imagen() -> None:
    preproceso = preprocesar(_dibujo(), OpcionesPreproceso())
    fuera = poner_a_fondo(preproceso, [Rectangulo(900, 900, 5, 5), Rectangulo(-50, -50, 20, 20)])
    assert np.array_equal(fuera.binaria, preproceso.binaria)
    assert not poner_a_fondo(preproceso, [Rectangulo(0, 0, 500, 300)]).binaria.any()


# Claves.
def test_claves_en_orden_de_lectura() -> None:
    rotulos = [
        _rotulo("abajo", 0, 200), _rotulo("derecha", 300, 0), _rotulo("izquierda", 10, 8),
        _rotulo("medio", 150, 100)]
    ordenados = asignar_claves(rotulos)
    assert [(r.clave, r.texto) for r in ordenados] == [
        ("a", "izquierda"), ("b", "derecha"), ("c", "medio"), ("d", "abajo")]
    assert asignar_claves(reversed(ordenados)) == ordenados


def test_los_que_se_dibujan_no_gastan_clave() -> None:
    rotulos = [_rotulo("uno", 0, 0), replace(_rotulo("dos", 0, 50), como_lineas=True), _rotulo("tres", 0, 90)]
    assert [r.clave for r in asignar_claves(rotulos)] == ["a", "", "b"]


def test_mas_de_26_claves() -> None:
    assert [clave(n) for n in (0, 25, 26, 27, 51, 52, 701)] == ["a", "z", "aa", "ab", "az", "ba", "zz"]


# Proceso.
@pytest.mark.parametrize("modo", list(ModoDeteccion))
def test_el_rotulo_no_se_detecta_como_lineas(modo: ModoDeteccion) -> None:
    opciones, filtro = OpcionesPreproceso(), OpcionesFiltro(modo=modo)
    reconocedor = _Falso(Palabra("Ebro", ZONA))
    proceso = Proceso(_dibujo(), PAGINA, reconocedor)
    assert proceso.rotulos_pendientes
    resultado = proceso.ejecutar(opciones, filtro)
    assert not proceso.rotulos_pendientes
    assert [r.texto for r in proceso.rotulos] == ["Ebro"] and proceso.rotulos[0].clave == "a"
    assert resultado.detectadas
    assert all(y > 150 for linea in resultado.detectadas for _, y in linea.puntos)
    proceso.ejecutar(OpcionesPreproceso(5), filtro)
    assert reconocedor.llamadas == 1  # una vez por imagen
    proceso.poner_rotulos(replace(r, como_lineas=True) for r in proceso.rotulos)
    sin_reconocedor = Proceso(_dibujo(), PAGINA).ejecutar(opciones, filtro)
    assert proceso.ejecutar(opciones, filtro).detectadas == sin_reconocedor.detectadas


def test_sin_ocr_se_detectan_las_lineas_y_queda_el_motivo() -> None:
    proceso = Proceso(_dibujo(), PAGINA, _Falso(error="falta el idioma"))
    assert len(proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro()).detectadas) == 2
    assert proceso.error_rotulos == "falta el idioma" and proceso.rotulos == ()


def test_otro_papel_conserva_los_rotulos_y_se_pueden_buscar_otra_vez() -> None:
    proceso = Proceso(_dibujo(), PAGINA, _Falso(Palabra("Ebro", ZONA)))
    proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    otro = proceso.con_pagina(Pagina.desde_formato("A3"))
    assert otro.rotulos == proceso.rotulos and not otro.rotulos_pendientes
    otro.poner_rotulos([*otro.rotulos, _rotulo("Mar", 10, 250)])
    otro.pedir_rotulos(_Falso(_palabra("Tajo", 300, 150)))
    otro.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert [r.texto for r in otro.rotulos] == ["Tajo", "Mar"]


# Proyecto y configuración.
def test_proyecto_con_rotulos_es_version_5(tmp_path: Path) -> None:
    rotulos = asignar_claves([_rotulo("Río Ebro", 10, 10), replace(_rotulo("x", 10, 90), como_lineas=True)])
    datos = cv2.imencode(".png", _dibujo())[1].tobytes()
    estado = EstadoProyecto(
        "mapa.png", PAGINA, OpcionesPreproceso(), OpcionesFiltro(), {}, frozenset(), frozenset(), rotulos)
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(Proyecto(datos, estado), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        assert json.loads(archivo.read("proyecto.json"))["version"] == 5
    abierto = abrir_proyecto(ruta)
    assert abierto == Proyecto(datos, estado)
    proceso = abierto.crear_proceso()
    assert proceso.rotulos == rotulos and not proceso.rotulos_pendientes


def test_configuracion_sin_opciones_de_rotulos(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    guardar_configuracion(Configuracion(pagina=PAGINA), ruta)
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["rotulos"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    leida = cargar_configuracion(ruta)
    assert leida == Configuracion(pagina=PAGINA) and leida.rotulos.buscar


# Leyenda y textos del panel.
def test_leyenda_delante_de_la_grafica() -> None:
    malla = Proceso(_dibujo(), PAGINA).ejecutar(OpcionesPreproceso(), OpcionesFiltro()).malla
    rotulos = asignar_claves([_rotulo("Río Ebro", 0, 0), replace(_rotulo("x", 0, 90), como_lineas=True)])
    texto, grafica = paginas_con_leyenda(malla, rotulos, "Rótulos de mapa")
    assert isinstance(texto, PaginaTexto) and grafica == PaginaGrafica(malla)
    lineas = [Traductor().a_texto(linea, Tabla.ESPANOL).strip() for linea in texto.lineas if linea]
    assert lineas == ["Rótulos de mapa", "a: Río Ebro"]
    assert paginas_con_leyenda(malla, rotulos[1:], "x") == [PaginaGrafica(malla)]


def test_texto_de_la_lista() -> None:
    rotulo = replace(
        Rotulo.crear("Río Ebro", Rectangulo(250, 10, 40, 20), Confianza.ALTA, Origen.OCR), clave="b")
    assert texto_rotulo(rotulo, 300, 300) == (
        "Rótulo b: Río Ebro, arriba a la derecha, confianza alta, se omite del dibujo")
    dibujado = replace(rotulo.con_texto("Ebro"), clave="", como_lineas=True)
    assert texto_rotulo(dibujado, 300, 300) == (
        "Rótulo sin clave: Ebro, arriba a la derecha, escrito a mano, se dibuja como líneas")
    assert lugar(Rectangulo(140, 140, 20, 20), 300, 300) == "en el centro"
    assert lugar(Rectangulo(400, 400, 20, 20), 300, 300) == "abajo a la derecha"


def test_idiomas_ofrecidos() -> None:
    opciones = idiomas_ofrecidos({"en-US": "inglés"}, "ca")
    assert [codigo for codigo, _ in opciones] == ["en-US", "es", "ca"]
    assert opciones[1][1].endswith("(no instalado en Windows)")
    assert idiomas_ofrecidos({"es-ES": "español"}, "es") == [("es-ES", "español")]
    assert posicion_idioma(opciones, "fr") is None


# OCR de Windows.
def test_girar_la_caja_del_ocr() -> None:
    assert girar((10, 20, 30, 40), 0.0, 200, 100, 2.0) == Rectangulo(5, 10, 15, 20)
    # Un cuarto de vuelta a la derecha: lo de arriba pasa a la derecha.
    assert girar((90, 0, 20, 10), np.pi / 2, 200, 200, 1.0) == Rectangulo(190, 90, 10, 20)


def _hay_ocr() -> bool:
    try:
        return sys.platform == "win32" and any(i.startswith("es") for i in idiomas_instalados())
    except ErrorOcr:
        return False


@pytest.mark.skipif(not _hay_ocr(), reason="sin OCR de Windows en castellano")
@pytest.mark.parametrize(("escala", "grosor"), [(1.5, 3), (0.5, 1)])
def test_ocr_real(escala: float, grosor: int) -> None:
    imagen = np.full((300, 500, 3), 255, np.uint8)
    cv2.putText(imagen, "Hola", (200, 150), cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor)
    rotulos = agrupar(ReconocedorWindows().reconocer(imagen))
    assert [r.texto for r in rotulos] == ["Hola"]
    filas, columnas = np.nonzero(imagen[:, :, 0] < 128)
    zona = rotulos[0].rectangulo
    assert abs(zona.x - columnas.min()) < 6 and abs(zona.y - filas.min()) < 6
    proceso = Proceso(imagen, PAGINA, ReconocedorWindows())
    assert proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro()).detectadas == []
    with pytest.raises(ErrorOcr, match="Add-WindowsCapability"):
        ReconocedorWindows("sw").reconocer(imagen)
