"""Copia en tinta: texto de cada línea, páginas, tamaños, espejo, calibración, imagen y lote."""

import json
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import pytest

from imabraille.gui.dialogo_tinta import leer_calibracion
from imabraille.impresion.exportadores import Formato
from imabraille.impresion.tinta_pdf import (
    AVISO_SIN_CALIBRAR,
    OpcionesTinta,
    avisos_tinta,
    exportar_tinta,
    generar_tinta,
)
from imabraille.nucleo.ajustes_tinta import AjustesTinta, Calibracion, ModoTinta
from imabraille.nucleo.braille.celdas import desde_brf
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import (
    emparejar_tinta,
    lineas_a_paginas,
    paginas_a_lineas,
    paginas_a_tinta,
    texto_a_paginas,
)
from imabraille.nucleo.configuracion import (
    Configuracion,
    cargar_configuracion,
    guardar_configuracion,
)
from imabraille.nucleo.conversion_documento import ConversorDocumento, EstadoDocumento
from imabraille.nucleo.documento_braille import DocumentoNoValido, PaginaGrafica, PaginaTexto
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.lectura.modelo import Documento, Imagen, Parrafo, Titulo
from imabraille.nucleo.lotes import Lote, OpcionesLote, ejecutar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.rotulos.claves import asignar_claves
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

PAGINA = Pagina.desde_formato("A4")
MM = 72 / 25.4
REAL = AjustesTinta(ModoTinta.REAL)


def _png() -> bytes:
    imagen = np.full((120, 160, 3), 255, np.uint8)
    imagen[60:63, 20:140] = 0
    return cv2.imencode(".png", imagen)[1].tobytes()


def _abrir(paginas, ajustes: AjustesTinta = REAL, pagina: Pagina = PAGINA) -> pdfium.PdfDocument:
    return pdfium.PdfDocument(generar_tinta(paginas, OpcionesTinta(pagina, ajustes)))


def _texto(hoja: pdfium.PdfPage) -> str:
    return hoja.get_textpage().get_text_range()


def _puntos(hoja: pdfium.PdfPage) -> np.ndarray:
    """Centros (x, y) de los puntos en mm desde arriba a la izquierda, ordenados."""
    alto = hoja.get_height()
    cajas = [
        objeto.get_bounds() for objeto in hoja.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_PATH])]
    return np.array(sorted(
        ((x0 + x1) / 2 / MM, (alto - (y0 + y1) / 2) / MM) for x0, y0, x1, y1 in cajas))


# Texto de cada línea braille.
def test_cada_linea_guarda_su_texto() -> None:
    bloques = [
        Bloque(desde_brf("UNO DOS TRES CUATRO"), Estilo.PARRAFO, "uno dos tres cuatro"),
        Bloque(desde_brf("A"), Estilo.TITULO, "Á"),
        Bloque(desde_brf("B\nC D"), Estilo.LISTA, "b\r\nc d"),
    ]
    hoja, = maquetar(bloques, 10, 20)
    assert hoja.tinta == ("uno dos", "tres", "cuatro", "", "Á", "", "b", "c d")
    assert len(hoja.tinta) == len(hoja.lineas)


def test_palabra_partida_y_palabras_que_no_coinciden() -> None:
    hoja, = maquetar([Bloque(desde_brf("ABCDEFGHIJKL"), Estilo.TITULO, "abcdefghijkl")], 10, 20)
    assert hoja.tinta == ("abcdefghi-", "jkl")
    hoja, = maquetar([Bloque(desde_brf("ABCDEF GHIJKL"), Estilo.TITULO, "a b c d")], 10, 20)
    assert hoja.tinta == ("a b", "c d")


def test_el_texto_sigue_a_su_linea_entre_paginas() -> None:
    hojas = maquetar([Bloque(desde_brf("A\nB\nC"), Estilo.TITULO, "a\nb\nc")], 10, 2)
    assert [hoja.tinta for hoja in hojas] == [("a", "b"), ("c",)]


def test_textos_con_braille_cambiado_a_mano() -> None:
    hojas = texto_a_paginas("uno\ndos\ntres", Tabla.ESPANOL, 20, 2)
    lineas, tinta = paginas_a_lineas(hojas, 2), paginas_a_tinta(hojas, 2)
    assert tinta == ["uno", "dos", "tres"]
    cambiadas = [(1,), lineas[0], (2,), lineas[2]]
    nueva = emparejar_tinta(cambiadas, lineas, tinta)
    assert nueva == ["", "uno", "", "tres"]
    paginas = lineas_a_paginas(cambiadas, 2, nueva)
    assert [p.tinta for p in paginas] == [("", "uno"), ("", "tres")]
    assert avisos_tinta(paginas, OpcionesTinta(PAGINA)) == (
        "Líneas braille sin su texto en tinta, porque no se conoce: 2.",)


# PDF.
def test_documento_paginas_tamano_y_texto(tmp_path: Path) -> None:
    documento = Documento("Ríos", [
        Titulo(1, "El río Ebro y la cigüeña"), *[Parrafo(f"Párrafo {n}.") for n in range(40)],
        Imagen(_png(), "Mapa"), Parrafo("Final."),
    ], [])
    pagina = Pagina.desde_formato("A4", horizontal=True)
    paginas = ConversorDocumento(documento).convertir(
        EstadoDocumento.inicial(documento, "r.docx", pagina)).paginas
    assert paginas[0].tinta[0] == "El río Ebro y la cigüeña"
    ruta = tmp_path / "copia ñ.pdf"
    assert exportar_tinta(paginas, OpcionesTinta(pagina, REAL), ruta) == (AVISO_SIN_CALIBRAR,)
    pdf = pdfium.PdfDocument(ruta.read_bytes())
    assert len(pdf) == len(paginas) >= 4
    for hoja in pdf:
        assert (hoja.get_width() / MM, hoja.get_height() / MM) == pytest.approx((297, 210), abs=0.1)
    assert "El río Ebro y la cigüeña" in _texto(pdf[0])
    assert [len(list(h.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]))) for h in pdf] == [
        int(isinstance(h, PaginaGrafica)) for h in paginas]


def test_posicion_de_los_puntos_y_calibracion() -> None:
    texto = PaginaTexto(((0, 0b101001), (0b000001,)))
    esperados = np.array([(10, 20), (16, 10), (18.5, 10), (18.5, 15)])
    np.testing.assert_allclose(_puntos(_abrir([texto])[0]), esperados, atol=0.02)

    medida = REAL.con_calibracion("everest-d", Calibracion(12.5, 7))
    np.testing.assert_allclose(
        _puntos(_abrir([texto], medida)[0]), esperados + (2.5, -3), atol=0.02)
    grafica = PaginaGrafica(MallaPuntos(PAGINA).con_puntos([(3, 5)]))
    np.testing.assert_allclose(_puntos(_abrir([grafica], medida)[0]), [(22.5, 13)], atol=0.02)


def test_modo_a4_encoge_la_hoja_entera() -> None:
    pagina = Pagina.desde_formato("A3")
    ultimo = MallaPuntos(pagina)
    ultimo.poner(ultimo.filas - 1, ultimo.columnas - 1)
    hoja = _abrir([PaginaGrafica(ultimo)], AjustesTinta(), pagina)[0]
    assert (hoja.get_width() / MM, hoja.get_height() / MM) == pytest.approx((210, 297), abs=0.1)
    (x, y), = _puntos(hoja)
    assert 180 < x < 200 and 265 < y < 287


@pytest.mark.parametrize("ajustes", [REAL, AjustesTinta()])
def test_espejo_invierte_las_x_y_el_texto_se_lee(ajustes: AjustesTinta) -> None:
    paginas = [
        *texto_a_paginas("Hola mundo", Tabla.ESPANOL, 20, 5),
        PaginaGrafica(MallaPuntos(PAGINA).con_puntos([(0, 0), (4, 7), (9, 30)]))]
    normal, espejo = _abrir(paginas, ajustes), _abrir(paginas, replace(ajustes, espejo=True))
    for hoja, reflejada in zip(normal, espejo, strict=True):
        puntos = _puntos(hoja)
        puntos[:, 0] = 210 - puntos[:, 0]
        otros = _puntos(reflejada)
        assert len(puntos) == len(otros) > 0
        np.testing.assert_allclose(
            puntos[np.lexsort(puntos.round(1).T)], otros[np.lexsort(otros.round(1).T)], atol=0.05)
    assert "Hola mundo" in _texto(espejo[0])


def test_avisos_de_calibracion() -> None:
    def avisos(ajustes: AjustesTinta) -> tuple[str, ...]:
        return avisos_tinta([PaginaGrafica(MallaPuntos(PAGINA))], OpcionesTinta(PAGINA, ajustes))

    assert avisos(REAL) == (AVISO_SIN_CALIBRAR,)
    assert avisos(REAL.con_calibracion("everest-d", Calibracion(10, 10))) == avisos(AjustesTinta()) == ()
    assert avisos(REAL.con_calibracion("basic-d", Calibracion(10, 10))) == (AVISO_SIN_CALIBRAR,)


def test_rotulos_en_su_sitio_leyenda_e_imagen_opcional() -> None:
    rotulos = asignar_claves([
        Rotulo.crear("Río Ebro", Rectangulo(20, 10, 30, 8)),
        replace(Rotulo.crear("Escala", Rectangulo(120, 100, 30, 8)), como_lineas=True)])
    paginas = paginas_con_leyenda(MallaPuntos(PAGINA), rotulos, "Leyenda de mapa", imagen=_png())
    pdf = _abrir(paginas)
    assert "Leyenda de mapa" in _texto(pdf[0]) and "a: Río Ebro" in _texto(pdf[0])
    assert "a: Río Ebro" in _texto(pdf[1]) and "Escala" in _texto(pdf[1])

    def imagen(ajustes: AjustesTinta) -> list[tuple[float, ...]]:
        hoja = _abrir(paginas, ajustes)[1]
        return [o.get_bounds() for o in hoja.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE])]

    (x0, _, x1, _), = imagen(REAL)
    assert x0 / MM == pytest.approx(10, abs=0.1)
    (e0, _, e1, _), = imagen(replace(REAL, espejo=True))
    assert (e0 / MM, e1 / MM) == pytest.approx((210 - x1 / MM, 210 - x0 / MM), abs=0.1)
    sin_imagen = replace(REAL, imagen=False)
    assert imagen(sin_imagen) == []
    assert "a: Río Ebro" in _texto(_abrir(paginas, sin_imagen)[1])


def test_texto_sin_margen_no_sale_de_la_hoja() -> None:
    pagina = Pagina.desde_formato("A4", margen_mm=0)
    hoja = PaginaTexto(((1,),) * pagina.lineas_por_pagina, ("l·l",) * pagina.lineas_por_pagina)
    pdf = _abrir([hoja], REAL, pagina)[0]
    assert _texto(pdf).count("l·l") == pagina.lineas_por_pagina
    assert min(o.get_bounds()[1] for o in pdf.get_objects(
        filter=[pdfium_c.FPDF_PAGEOBJ_TEXT])) >= 0


def test_pagina_que_no_corresponde() -> None:
    with pytest.raises(DocumentoNoValido):
        generar_tinta([PaginaTexto(((1,) * 33,))], OpcionesTinta(PAGINA))


# Ajustes y lote.
def test_leer_calibracion() -> None:
    assert leer_calibracion(" ", "") is None
    assert leer_calibracion("10,5", " 9.25 ") == Calibracion(10.5, 9.25)
    for medidas in (("10", ""), ("x", "1"), ("-1", "5"), ("nan", "5"), ("5", "101")):
        with pytest.raises(ValueError):
            leer_calibracion(*medidas)


def test_los_ajustes_se_recuerdan(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(
        tinta=AjustesTinta(ModoTinta.REAL, True, False, {"everest-d": Calibracion(10.5, 9)}))
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    antigua = json.loads(ruta.read_text(encoding="utf-8"))
    tinta = antigua["configuracion"]["tinta"]
    tinta["calibracion"] = tinta.pop("calibraciones")["everest-d"]  # antes de la etapa 46
    ruta.write_text(json.dumps(antigua), encoding="utf-8")
    assert cargar_configuracion(ruta) == configuracion
    del antigua["configuracion"]["tinta"]
    ruta.write_text(json.dumps(antigua), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()


def test_lote_en_pdf(tmp_path: Path) -> None:
    (tmp_path / "mapa.png").write_bytes(_png())
    (tmp_path / "nota.txt").write_text("Buenos días.", encoding="utf-8")
    opciones = OpcionesLote(PAGINA, next(iter(PREAJUSTES)), formato=Formato.PDF, tinta=REAL)
    informe = ejecutar(
        Lote((tmp_path / "mapa.png", tmp_path / "nota.txt"), opciones, tmp_path / "salida"),
        lambda _avance: None, lambda: False)
    mapa, nota = informe.resultados
    assert [r.salida.name for r in informe.resultados] == ["mapa.pdf", "nota.pdf"]
    assert AVISO_SIN_CALIBRAR in mapa.avisos
    assert mapa.paginas[0].imagen == b""
    pdf = pdfium.PdfDocument(mapa.salida.read_bytes())
    assert list(pdf[0].get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]))
    assert "Buenos días." in _texto(pdfium.PdfDocument(nota.salida.read_bytes())[0])
