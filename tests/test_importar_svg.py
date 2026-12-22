"""Importación de SVG: líneas, capas, rótulos, regiones, tamaño real, avisos, proyecto y lote."""

import base64
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.gui.panel_importados import filas_importados
from imabraille.impresion.exportadores import Formato
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.importacion.modelo import ErrorImportacion, Importacion
from imabraille.nucleo.importacion.svg import importar_svg, leer_svg
from imabraille.nucleo.linea import Color, Linea, Orientacion
from imabraille.nucleo.lotes import Lote, OpcionesLote, buscar_archivos, ejecutar
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto import EstadoProyecto, Proyecto, abrir_proyecto, guardar_proyecto

PAGINA = Pagina.desde_formato("A4")
CAPAS = """
<g inkscape:groupmode="layer" inkscape:label="Ríos">
  <path id="ebro" inkscape:label="Ebro" d="M0 0 L90 40"/><g><path id="duero" d="M0 20 L90 60"/></g>
</g>
<g inkscape:groupmode="layer" inkscape:label="Fronteras"><path id="f" d="M0 80 H90"/></g>"""


def svg(contenido: str, atributos: str = 'viewBox="0 0 100 100"') -> bytes:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        f'{atributos}><g fill="none" stroke="black">{contenido}</g></svg>').encode()


def leer(contenido: str, atributos: str = 'viewBox="0 0 100 100"') -> Importacion:
    return leer_svg(svg(contenido, atributos), "dibujo.svg", PAGINA)


def proceso_de(contenido: str, atributos: str = 'viewBox="0 0 100 100"', real: bool = False) -> Proceso:
    return Proceso.desde_datos(
        svg(contenido, atributos), "dibujo.svg", PAGINA, tamano_real=real)


def ejecutar_proceso(proceso: Proceso, **filtro: object):
    return proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro(**filtro))


def lado(linea: Linea, eje: int) -> int:
    valores = [p[eje] for p in linea.puntos]
    return max(valores) - min(valores)


def png(imagen: np.ndarray) -> str:
    return base64.b64encode(cv2.imencode(".png", imagen)[1].tobytes()).decode()


def test_rectangulo_con_transform() -> None:
    (linea,) = leer(
        '<rect id="r" width="20" height="10" stroke="red" stroke-width="2" '
        'transform="translate(5,5) rotate(90) scale(2)"/>').lineas
    assert linea.identificador == "r" and linea.cerrada and len(linea.puntos) == 4
    assert linea.color is Color.ROJO and linea.capa == ""
    assert (lado(linea, 0), lado(linea, 1)) == pytest.approx((1000, 1999), abs=1)
    assert linea.grosor_px == pytest.approx(4 * 1999 / 40, rel=0.01)


def test_curva_de_bezier() -> None:
    (linea,) = leer('<path d="M0 0 C 0 40 40 40 40 0"/>').lineas
    puntos = np.array(linea.puntos, float)
    assert not linea.cerrada and linea.orientacion is Orientacion.CURVA
    assert lado(linea, 1) / lado(linea, 0) == pytest.approx(0.75, abs=0.01)
    mm = leer('<path d="M0 0 C 0 40 40 40 40 0"/>').encajar(PAGINA).mm_por_px
    assert np.hypot(*np.diff(puntos, axis=0).T).max() * mm <= 0.5 + 2 * mm


def test_subtrazados_y_repetidos_tienen_identificador_propio() -> None:
    lineas = leer(
        '<path id="a" d="M0 0H9V9H0z M20 0H29V9"/><path id="a-2" d="M0 50H50"/>').lineas
    assert sorted(li.identificador for li in lineas) == ["a", "a-2", "a-3"]
    assert sum(li.cerrada for li in lineas) == 1


def test_capas_de_inkscape() -> None:
    proceso = proceso_de(CAPAS)
    capas = {li.identificador: li.capa for li in proceso.importacion.lineas}
    assert capas == {"ebro": "Ríos", "duero": "Ríos", "f": "Fronteras"}
    resultado = ejecutar_proceso(proceso, capas_ocultas=frozenset({"Ríos"}))
    assert [li.identificador for li in resultado.conservadas] == ["f"]
    assert len(resultado.detectadas) == 3
    manual = proceso.ejecutar(
        OpcionesPreproceso(), OpcionesFiltro(capas_ocultas=frozenset({"Ríos"})), {"ebro": True})
    assert {li.identificador for li in manual.conservadas} == {"f", "ebro"}


def test_filas_del_panel() -> None:
    proceso = proceso_de(CAPAS + '<g mask="url(#m)"/><g mask="url(#m)"/>')
    filas = filas_importados(
        ejecutar_proceso(proceso).detectadas, proceso.importacion,
        OpcionesFiltro(capas_ocultas=frozenset({"Fronteras"})), proceso.encaje.mm_por_px, {"duero": False})
    assert [f.texto for f in filas] == [
        "Aviso: 2 máscaras ignoradas.", "Capa Ríos: 2 líneas, visible", "Línea Ebro, visible",
        "Línea duero, oculta, desactivada a mano", "Capa Fronteras: 1 línea, oculta",
        "Línea f, oculta, capa oculta"]


def test_texto_pasa_a_rotulo() -> None:
    proceso = proceso_de(
        '<path d="M0 0H100V100"/><text x="50" y="50" font-size="10" text-anchor="middle">'
        '<tspan>Río</tspan>\n <tspan font-weight="bold">Ebro</tspan>'
        '<tspan x="50" dy="12">y Delta</tspan></text>')
    (rotulo,) = proceso.rotulos
    assert (rotulo.texto, rotulo.clave) == ("Río Ebro y Delta", "a")
    x, y = rotulo.rectangulo.centro
    assert x == pytest.approx(1000, abs=20) and y == pytest.approx(1000, abs=60)
    assert len(proceso.importacion.lineas) == 1
    con_clave = ejecutar_proceso(proceso)
    proceso.poner_rotulos(())
    sin_clave = ejecutar_proceso(proceso)
    assert con_clave.malla.contar() > sin_clave.malla.contar()


def test_relleno_sin_trazo_pasa_a_region() -> None:
    proceso = proceso_de(
        '<g stroke="none"><rect id="mar" fill="#88f" width="100" height="100"/>'
        '<rect id="isla" inkscape:label="Isla" fill="green" x="30" y="30" width="30" height="30"/>'
        '<rect id="lago" inkscape:label="Lago" fill="white" x="5" y="70" width="20" height="20"/></g>',
        'viewBox="0 0 120 120"')
    assert {li.identificador for li in proceso.importacion.lineas} == {"mar", "isla", "lago"}
    assert not any(r.trama for r in ejecutar_proceso(proceso).texturas.regiones)
    proceso.proponer_regiones()
    regiones = {r.identificador: r for r in ejecutar_proceso(proceso).texturas.regiones}
    assert set(regiones) == {"mar", "isla", "lago"}
    assert regiones["isla"].nombre == "Isla" and regiones["lago"].trama is None
    assert regiones["mar"].trama and regiones["isla"].trama is not regiones["mar"].trama


def test_tamano_real_en_mm() -> None:
    contenido, atributos = '<path d="M20 10 H120"/>', 'width="100mm" height="50mm" viewBox="0 0 200 100"'
    proceso = proceso_de(contenido, atributos, real=True)
    assert proceso.tamano_real
    columnas = np.flatnonzero(ejecutar_proceso(proceso).malla.matriz.any(axis=0))
    largo = (columnas[-1] - columnas[0]) * PAGINA.distancia_mm
    assert largo == pytest.approx(50, abs=PAGINA.distancia_mm)
    ajustado = np.flatnonzero(ejecutar_proceso(proceso_de(contenido, atributos)).malla.matriz.any(axis=0))
    assert ajustado[-1] - ajustado[0] == PAGINA.columnas - 1
    assert leer(contenido).mm_por_px is None


def test_a_tamano_real_no_cabe() -> None:
    proceso = proceso_de('<path d="M0 0 H250"/>', 'width="250mm" height="50mm" viewBox="0 0 250 50"', real=True)
    assert not proceso.tamano_real
    en_a3 = proceso.con_pagina(Pagina.desde_formato("A3"), tamano_real=True)
    assert en_a3.tamano_real and not en_a3.con_pagina(PAGINA).tamano_real


def test_avisos_y_definiciones() -> None:
    importacion = leer(
        '<clipPath id="c"><rect width="9" height="9"/></clipPath><mask id="m"><rect width="9" height="9"/></mask>'
        '<marker id="k"><path d="M0 0L5 5"/></marker>'
        '<path id="a" d="M0 0H50" clip-path="url(#c)" stroke-dasharray="4 2"/>'
        '<path id="b" d="M0 9H50" style="mask:url(#m);marker-end:url(#k)"/>'
        '<path id="lejos" d="M300 300H400"/><g display="none"><path id="oculta" d="M0 5H9"/></g>'
        '<path id="invisible" visibility="hidden" d="M0 5H9"/>')
    assert {li.identificador for li in importacion.lineas} == {"a", "b"}
    assert list(importacion.avisos) == [
        "1 recorte ignorado.", "1 máscara ignorada.", "1 línea sin sus flechas o marcadores.",
        "1 línea discontinua se dibuja continua.", "1 elemento fuera de la página, ignorado."]


def test_svg_anidado_en_su_sitio() -> None:
    lineas = leer(
        '<rect id="marco" width="100" height="100"/><svg x="50" y="50" width="50" height="50" '
        'viewBox="0 0 10 10"><path id="dentro" d="M0 0H10"/></svg>').lineas
    dentro = next(li for li in lineas if li.identificador == "dentro")
    assert dentro.puntos[0] == pytest.approx((1000, 1000), abs=1) and lado(dentro, 0) == pytest.approx(1000, abs=1)


def test_imagen_incrustada_y_enlazada() -> None:
    dibujo = np.full((100, 200, 3), 255, np.uint8)
    cv2.line(dibujo, (20, 50), (180, 50), (0, 0, 0), 3)
    proceso = proceso_de(
        f'<path id="p" d="M0 0H100V100"/><image id="i" x="50" y="50" width="50" height="25" '
        f'xlink:href="data:image/png;base64,{png(dibujo)}"/><image width="5" height="5" href="C:/foto.png"/>')
    detectadas = {li.identificador.split("/")[0]: li for li in ejecutar_proceso(proceso).detectadas}
    assert set(detectadas) == {"p", "i"}
    assert detectadas["i"].puntos[0] == pytest.approx((1100, 1250), abs=15)
    assert [a[:8] for a in proceso.importacion.avisos] == ["1 imagen", "1 imagen"]


@pytest.mark.parametrize("datos", [b"", b"no es xml", b"<html/>", svg(""), svg('<path d="M5 5"/>')])
def test_archivos_no_validos(datos: bytes) -> None:
    with pytest.raises(ErrorImportacion):
        leer_svg(datos, "malo.svg", PAGINA)


def test_uso_recursivo_no_cuelga() -> None:
    with pytest.raises(ErrorImportacion):
        leer('<g id="a"><path d="M0 0H9"/><use xlink:href="#a"/></g>')


def test_proyecto_ida_y_vuelta(tmp_path: Path) -> None:
    datos = svg(CAPAS + '<text x="9" y="9">Uno</text>', 'width="90mm" height="90mm" viewBox="0 0 90 90"')
    proceso = Proceso.desde_datos(datos, "mapa.svg", PAGINA)
    estado = EstadoProyecto(
        "mapa.svg", PAGINA, OpcionesPreproceso(), OpcionesFiltro(), {"ebro": False}, frozenset(),
        frozenset(), proceso.rotulos, (), frozenset({"Fronteras"}), True)
    ruta = tmp_path / "mapa.imabraille"
    guardar_proyecto(Proyecto(datos, estado), ruta)
    abierto = abrir_proyecto(ruta)
    assert abierto.estado == estado and abierto.datos_imagen == datos
    vuelto = abierto.crear_proceso()
    assert vuelto.tamano_real and vuelto.rotulos == proceso.rotulos


def test_lote_con_leyenda(tmp_path: Path) -> None:
    (tmp_path / "mapa.svg").write_bytes(svg(CAPAS + '<text x="50" y="50">Ebro</text>'))
    assert importar_svg(tmp_path / "mapa.svg", PAGINA).rotulos
    archivos = buscar_archivos(tmp_path)
    assert [a.name for a in archivos] == ["mapa.svg"]
    for formato in (Formato.IBE, Formato.PDF):
        informe = ejecutar(
            Lote(archivos, OpcionesLote(PAGINA, next(iter(PREAJUSTES)), formato=formato), tmp_path / "s"),
            lambda _a: None, lambda: False)
        (resultado,) = informe.resultados
        assert resultado.error == "" and len(resultado.paginas) == 2
