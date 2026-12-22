"""Papel microcapsulado: colores, tamaños, celda braille, edición, rótulos, tramas y lote."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pytest

from imabraille.__main__ import main
from imabraille.gui.microcapsulado import leer_grosor
from imabraille.impresion.exportadores import Formato
from imabraille.impresion.microcapsulado import (
    OpcionesMicrocapsulado, PapelNoValido, exportar_microcapsulado, generar_microcapsulado,
)
from imabraille.impresion.prueba_microcapsulado import (
    GROSORES_MM, X0, Y_GROSORES, ENTRE_LINEAS, Y_SIMBOLOS, LADO, ENTRE_CUADRADOS,
    prueba_microcapsulado,
)
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado, ModoRotulos
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.configuracion import (
    Configuracion, cargar_configuracion, guardar_configuracion,
)
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.lotes import Lote, OpcionesLote, ejecutar
from imabraille.nucleo.microcapsulado import componer
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

PAGINA = Pagina.desde_formato("A4")
MM = 72 / 25.4
PX_MM = 10  # al rasterizar
MARGEN = 10.0


def _abrir(paginas, pagina: Pagina = PAGINA, papel: str | None = None, **ajustes):
    datos, avisos = generar_microcapsulado(
        paginas, OpcionesMicrocapsulado(pagina, papel, ajustes=AjustesMicrocapsulado(**ajustes)))
    return pdfium.PdfDocument(datos), avisos


def _raster(hoja: pdfium.PdfPage, suave: bool = False) -> np.ndarray:
    """Color BGR de cada píxel, a 10 por mm."""
    return hoja.render(
        scale=PX_MM / MM, no_smoothpath=not suave, no_smoothtext=not suave).to_numpy()[..., :3]


def _negro(hoja: pdfium.PdfPage) -> np.ndarray:
    return _raster(hoja)[..., 0] < 128


def _en(negro: np.ndarray, x: float, y: float) -> bool:
    """Si hay tinta a esos mm del primer punto."""
    return bool(negro[round((y + MARGEN) * PX_MM), round((x + MARGEN) * PX_MM)])


def _imagen_con_linea() -> np.ndarray:
    imagen = np.full((270, 180, 3), 255, np.uint8)
    imagen[100:103, 20:160] = 0
    return imagen


def _procesar(proceso: Proceso):
    return proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())


# Página de prueba.
def test_solo_blanco_y_negro() -> None:
    documento, avisos = _abrir([prueba_microcapsulado(PAGINA)])
    raster = _raster(documento[0])
    assert np.unique(raster).tolist() == [0, 255]
    assert (raster == raster[..., :1]).all()  # los tres canales iguales: ni rojo ni azul puros
    assert avisos == ()


@pytest.mark.parametrize("papel, medidas", [("A4", (210, 297)), ("A3", (297, 420))])
def test_tamano_de_pagina(papel: str, medidas: tuple[int, int]) -> None:
    for horizontal in (False, True):
        pagina = Pagina.desde_formato("A4", horizontal)
        documento, _ = _abrir([prueba_microcapsulado(pagina)], pagina, papel)
        esperadas = medidas[::-1] if horizontal else medidas
        assert np.allclose(np.array(documento[0].get_size()) / MM, esperadas, atol=0.05)


def test_no_se_reduce_para_que_quepa() -> None:
    pagina = Pagina.desde_formato("A3")
    with pytest.raises(PapelNoValido, match="no cabe a tamaño real en A4"):
        _abrir([prueba_microcapsulado(pagina)], pagina, "A4")
    assert _abrir([prueba_microcapsulado(pagina)], pagina)[0][0].get_height() > 1100


def test_grosores_y_simbolos_miden_lo_suyo() -> None:
    negro = _negro(_abrir([prueba_microcapsulado(PAGINA)])[0][0])
    columna = round((60 + MARGEN) * PX_MM)
    for n, grosor in enumerate(GROSORES_MM):
        centro = round((Y_GROSORES + n * ENTRE_LINEAS + MARGEN) * PX_MM)
        medido = negro[centro - 40:centro + 40, columna].sum() / PX_MM
        assert medido == pytest.approx(grosor, abs=0.11)
    for n, (diametro, relleno) in enumerate(((4, True), (6, False), (4, True))):
        x, y = X0 + LADO / 2 + n * ENTRE_CUADRADOS, Y_SIMBOLOS
        cx, cy = (round((v + MARGEN) * PX_MM) for v in (x, y))
        zona = negro[cy - 45:cy + 45, cx - 45:cx + 45]
        columnas = np.flatnonzero(zona.any(axis=0))
        assert (np.ptp(columnas) + 1) / PX_MM == pytest.approx(diametro, abs=0.3)
        assert _en(negro, x, y) is relleno


def test_cada_trama_es_distinta_y_deja_margen() -> None:
    grafico = componer(prueba_microcapsulado(PAGINA), Tabla.ESPANOL, 1.0, True)
    assert grafico.rayas and grafico.puntos_trama
    negro = _negro(_abrir([prueba_microcapsulado(PAGINA)])[0][0])
    dibujos = []
    for n, _ in enumerate(Trama):
        x, y = X0 + n % 3 * ENTRE_CUADRADOS, 105 + n // 3 * ENTRE_CUADRADOS
        f, c = round((y + MARGEN) * PX_MM), round((x + MARGEN) * PX_MM)
        interior = negro[f + 10:f + 390, c + 10:c + 390]
        # Los 4 mm del margen, menos medio grosor de la línea, de la raya y del punto.
        assert not interior[:20].any() and not interior[:, :20].any()
        assert interior[40:-40, 40:-40].any()
        dibujos.append(interior.tobytes())
    assert len(set(dibujos)) == len(Trama)


# Braille.
def test_celda_braille_de_2_5_mm() -> None:
    hoja = PaginaTexto(((0b111111, 0b000001), (0b000001,)))
    documento, _ = _abrir([hoja])
    alto = documento[0].get_height()
    centros = np.array([
        ((x0 + x1) / 2 / MM, (alto - (y0 + y1) / 2) / MM, (x1 - x0) / MM)
        for x0, y0, x1, y1 in (objeto.get_bounds() for objeto in documento[0].get_objects())])
    primera = centros[:6, :2] - centros[0, :2]
    esperada = [(0, 0), (0, 2.5), (0, 5), (2.5, 0), (2.5, 2.5), (2.5, 5)]
    assert np.allclose(primera, esperada, atol=0.05)
    assert np.allclose(centros[6:, :2] - centros[0, :2], [(6, 0), (0, 10)], atol=0.05)
    assert np.allclose(centros[:, 2], 1.5, atol=0.05)


def _con_rotulo(texto: str, ancho: int = 60) -> tuple[Proceso, list]:
    proceso = Proceso(_imagen_con_linea(), PAGINA)
    proceso.poner_rotulos([Rotulo.crear(texto, Rectangulo(60, 30, ancho, 12))])
    resultado = _procesar(proceso)
    return proceso, paginas_con_leyenda(
        resultado.malla, proceso.rotulos, "Leyenda", encaje=proceso.encaje, origen=resultado.origen)


def test_rotulo_dentro_o_en_leyenda() -> None:
    proceso, paginas = _con_rotulo("Ebro")
    assert len(paginas) == 2
    dentro = componer(paginas[1], Tabla.ESPANOL, 1.0, True)
    assert [t.tinta for t in dentro.textos] == ["Ebro"] and not dentro.resumidos
    x, y = proceso.encaje.a_mm(*proceso.rotulos[0].rectangulo.centro)
    assert abs(dentro.textos[0].mm[0] + 14.25 - x) < 3 and abs(dentro.textos[0].mm[1] + 2.5 - y) < 2
    # La leyenda solo hace falta si el rótulo no está escrito en el gráfico.
    assert len(_abrir(paginas)[0]) == 1
    assert len(_abrir(paginas, rotulos=ModoRotulos.LEYENDA)[0]) == 2
    aparte = componer(paginas[1], Tabla.ESPANOL, 1.0, False)
    assert [t.tinta for t in aparte.textos] == ["a"]


def test_rotulo_que_no_cabe_lleva_su_clave_y_sigue_en_la_leyenda() -> None:
    _, paginas = _con_rotulo("Confederación Hidrográfica del Guadalquivir")
    documento, avisos = _abrir(paginas)
    assert len(documento) == 2
    assert [str(a) for a in avisos] == [
        "No caben enteros los rótulos a: llevan su clave y están en la leyenda."]


def test_tinta_solo_si_se_pide_y_con_aviso() -> None:
    _, paginas = _con_rotulo("Ebro")
    sin, avisos = _abrir(paginas)
    assert not sin[0].get_textpage().get_text_range().strip() and avisos == ()
    con, avisos = _abrir(paginas, tinta=True)
    assert "Ebro" in con[0].get_textpage().get_text_range()
    assert "puede hincharse" in avisos[0]


# Edición a mano.
def test_punto_borrado_se_tapa_y_punto_anadido_se_dibuja() -> None:
    proceso = Proceso(_imagen_con_linea(), PAGINA)
    resultado = _procesar(proceso)
    puntos = sorted(resultado.origen.vectorial.generados)
    fila, columna = puntos[len(puntos) // 2]
    y_linea = resultado.origen.vectorial.trazos[0].mm[0, 1]

    def negro() -> np.ndarray:
        malla = proceso.edicion.aplicar(resultado.conversion.malla)
        documento, _ = _abrir([PaginaGrafica(malla, origen=resultado.origen)])
        return _negro(documento[0])

    assert _en(negro(), columna * 2, y_linea)
    proceso.edicion.borrar(fila, columna)
    proceso.edicion.poner(fila + 20, columna)
    editado = negro()
    assert not _en(editado, columna * 2, y_linea)
    assert _en(editado, columna * 2 - 6, y_linea) and _en(editado, columna * 2 + 6, y_linea)
    cx, cy = round((columna * 2 + MARGEN) * PX_MM), round(((fila + 20) * 2 + MARGEN) * PX_MM)
    zona = editado[cy - 15:cy + 15, cx - 15:cx + 15]
    assert zona.any(axis=0).sum() / PX_MM == pytest.approx(1.5, abs=0.15)
    proceso.edicion.borrar_varios(puntos)
    proceso.edicion.borrar(fila + 20, columna)
    assert not negro().any()


# Archivo, órdenes, lote y configuración.
def test_exportar_y_orden_de_prueba(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    ruta = tmp_path / "micro.pdf"
    exportar_microcapsulado([prueba_microcapsulado(PAGINA)], OpcionesMicrocapsulado(PAGINA), ruta)
    assert len(pdfium.PdfDocument(ruta.read_bytes())) == 1
    assert main(["prueba-microcapsulado", "--papel", "A3", "--salida", str(ruta)]) == 0
    assert "100 %" in capsys.readouterr().out
    assert pdfium.PdfDocument(ruta.read_bytes())[0].get_width() / MM == pytest.approx(297, abs=0.05)


def test_lote_en_microcapsulado(tmp_path: Path) -> None:
    dibujo = tmp_path / "mapa.svg"
    dibujo.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="180mm"'
        ' viewBox="0 0 180 180">'
        '<path d="M10 100 H170" stroke="black" fill="none"/><text x="60" y="40">Ebro</text></svg>',
        encoding="utf-8")
    opciones = OpcionesLote(PAGINA, next(iter(PREAJUSTES)), formato=Formato.MICROCAPSULADO)
    informe = ejecutar(
        Lote((dibujo,), opciones, tmp_path / "salida"), lambda _a: None, lambda: False)
    assert not informe.errores
    documento = pdfium.PdfDocument((tmp_path / "salida" / "mapa.pdf").read_bytes())
    assert len(documento) == 1  # el rótulo está dentro y no hace falta la leyenda
    assert len(informe.paginas) == 2  # al imprimir el lote en la Index, sí
    documento.close()


def test_ajustes_validos_y_recordados(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    ajustes = AjustesMicrocapsulado(1.5, ModoRotulos.LEYENDA, True)
    guardar_configuracion(replace(Configuracion(), microcapsulado=ajustes), ruta)
    assert cargar_configuracion(ruta).microcapsulado == ajustes
    assert leer_grosor(" 1,5 ") == 1.5
    for texto in ("", "grueso"):
        with pytest.raises(ValueError, match="1,5"):
            leer_grosor(texto)
    for grosor in (0.4, 2.1, float("nan")):
        with pytest.raises(ValueError, match="entre 0,5 y 2,0"):
            AjustesMicrocapsulado(grosor)
