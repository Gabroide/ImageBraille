"""Estadística: lectura de datos, resumen, cada tipo de gráfico, avisos e informe."""

from pathlib import Path

import numpy as np
import pytest
from openpyxl import Workbook

from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.i18n import CASTELLANO, Contenido, contenido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.estadistica.barras import repartir
from imabraille.nucleo.estadistica.datos import (
    Datos, ErrorEstadistica, Serie, hojas_de, leer_archivo, leer_texto,
)
from imabraille.nucleo.estadistica.graficos import (
    GraficoTactil, OpcionesGrafico, TipoGrafico, dibujar_grafico,
)
from imabraille.nucleo.estadistica.informe import componer_grafico, redactar_grafico
from imabraille.nucleo.estadistica.resumen import agrupar_en_intervalos, frecuencias, resumir
from imabraille.nucleo.estadistica.textos import TEXTOS
from imabraille.nucleo.funciones.informe import como_texto
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
CINCO = "Lunes;3\nMartes;2\nMiércoles;5\nJueves;1,5\nViernes;4"


def _dibujar(
    datos: Datos | str, tipo: TipoGrafico, pagina: Pagina = PAGINA, **opciones
) -> GraficoTactil:
    if isinstance(datos, str):
        datos = leer_texto(datos)
    return dibujar_grafico(datos, OpcionesGrafico(tipo, **opciones), pagina)


def _categorias(valores: list[float]) -> Datos:
    nombres = tuple(f"c{i}" for i in range(len(valores)))
    return Datos(nombres, (Serie("", tuple(valores)),))


# Lectura

def test_csv_con_punto_y_coma_y_coma_decimal(tmp_path: Path) -> None:
    ruta = tmp_path / "datos.csv"
    ruta.write_bytes("Día;Ventas;Compras\nMiércoles;3,5;-1\n\nJueves;1.234,5;2\n".encode("cp1252"))
    datos = leer_archivo(ruta)
    assert datos.categorias == ("Miércoles", "Jueves")
    assert datos.series == (Serie("Ventas", (3.5, 1234.5)), Serie("Compras", (-1, 2)))
    assert datos.nombre_categorias == "Día"


@pytest.mark.parametrize(("texto", "valores"), [
    ("a,1.5\nb,2", (1.5, 2)), ("a\t1,5\nb\t2", (1.5, 2)), ("a; 1,5\nb; 2", (1.5, 2)),
    ('"a, b",1.5\nc,2', (1.5, 2)), ("3,5\n4,25", (3.5, 4.25)), ("Nota\n3,5\n4", (3.5, 4)),
    ("a;1,234\nb;\u22122", (1.234, -2)),
])
def test_separadores_y_decimales(texto: str, valores: tuple[float, ...]) -> None:
    (serie,) = leer_texto(texto).series
    assert serie.valores == valores


def test_lista_de_textos_y_anos_como_titulos() -> None:
    textos = leer_texto("rojo\nazul\nrojo")
    assert textos.categorias == ("rojo", "azul", "rojo") and not textos.series
    assert leer_texto("color\nrojo\nazul", cabecera=True).nombre_categorias == "color"
    assert [s.nombre for s in leer_texto(";2020;2021\na;1;2").series] == ["2020", "2021"]


@pytest.mark.parametrize(("texto", "linea", "columna", "causa"), [
    ("a;1\nb;x", 2, 2, "«x» no es un número"), ("a;1\n\nb", 3, 2, "falta el valor"),
    ("a;1\n;2", 2, 1, "falta la categoría"), ("a;1\nb;2;3", 2, 3, "sobra un valor"),
    ("a;1\nb\nc", 2, 2, "falta el valor"), ("a;1;2;3;4", 1, 5, "más de 3 columnas"), ("a;1\nb;1.234", 2, 2, "escriba 1234 o 1,234"),
    ("5\nseis\n7", 2, 1, "«seis» no es un número"),
])
def test_errores_dicen_linea_y_columna(texto: str, linea: int, columna: int, causa: str) -> None:
    with pytest.raises(ErrorEstadistica, match=causa) as error:
        leer_texto(texto)
    assert (error.value.linea, error.value.columna) == (linea, columna)
    assert f"línea {linea}, columna {columna}" in str(error.value)


@pytest.mark.parametrize("texto", ["", "  \n\n", "a;b", 'a;"1\nb;2'])
def test_sin_datos_o_mal_cerrados(texto: str) -> None:
    with pytest.raises(ErrorEstadistica):
        leer_texto(texto)


def test_xlsx_por_hojas(tmp_path: Path) -> None:
    ruta = tmp_path / "libro.xlsx"
    libro = Workbook()
    primera = libro.active
    primera.title = "Uno"
    for fila in (("Año", "Lluvia"), (2020, 3.5), (2021, 4)):
        primera.append(fila)
    otra = libro.create_sheet("Dos")
    otra["B3"], otra["C3"], otra["B4"], otra["C4"] = "x", 7, "y", "ocho"
    libro.save(ruta)
    datos = leer_archivo(ruta)
    assert datos.categorias == ("2020", "2021") and datos.abscisas == (2020, 2021)
    assert datos.series == (Serie("Lluvia", (3.5, 4)),)
    assert hojas_de(ruta) == ["Uno", "Dos"]
    with pytest.raises(ErrorEstadistica, match="fila 4, columna C: «ocho»"):
        leer_archivo(ruta, "Dos")
    with pytest.raises(ErrorEstadistica, match="no tiene la hoja"):
        leer_archivo(ruta, "Tres")


def test_archivo_no_valido(tmp_path: Path) -> None:
    falso = tmp_path / "falso.xlsx"
    falso.write_text("no es un libro")
    with pytest.raises(ErrorEstadistica, match="XLSX válido"):
        leer_archivo(falso)
    with pytest.raises(ErrorEstadistica, match="Use CSV o XLSX"):
        leer_archivo(tmp_path / "datos.xls")


# Resumen

def test_medidas() -> None:
    r = resumir([1, 2, 3, 4, 100])
    assert (r.n, r.media, r.mediana, r.cuartil_1, r.cuartil_3) == (5, 22, 3, 2, 4)
    assert (r.minimo, r.maximo, r.rango, r.modas) == (1, 100, 99, ())
    assert r.desviacion_poblacional == pytest.approx(39.0128, abs=1e-4)
    assert r.desviacion_muestral == pytest.approx(43.6177, abs=1e-4)


def test_modas_y_un_solo_dato() -> None:
    assert resumir([2, 1, 2, 3, 1]).modas == (1, 2)
    assert resumir([5, 5]).modas == (5,)
    assert resumir([7]).desviacion_muestral is None


def test_frecuencias() -> None:
    tabla = frecuencias(["rojo", "azul", "rojo", "verde"])
    assert [(f.categoria, f.absoluta, f.relativa) for f in tabla] == [
        ("rojo", 2, 0.5), ("azul", 1, 0.25), ("verde", 1, 0.25)]


def test_intervalos() -> None:
    sturges = agrupar_en_intervalos(list(range(50)))
    assert sturges.cuentas == (7, 7, 7, 7, 7, 7, 8)
    decimales = agrupar_en_intervalos([0.1, 0.3, 0.3, 0.6], ancho=0.1)
    assert decimales.bordes == (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)
    assert decimales.cuentas == (1, 0, 2, 0, 1)  # el 0,6 está en el último, que es cerrado
    assert agrupar_en_intervalos([4, 4]).cuentas == (2,)
    for mal in ({"cantidad": 0}, {"ancho": -1}, {"ancho": 1e-6}, {"cantidad": 2, "ancho": 1}):
        with pytest.raises(ErrorEstadistica):
            agrupar_en_intervalos([1, 2], **mal)


# Gráficos

def test_5_barras_caben_con_sus_medidas() -> None:
    g = _dibujar(CINCO, TipoGrafico.BARRAS)
    assert g.malla is not None and not g.avisos
    assert [c.texto for c in g.claves] == list("abcde")
    (eje,) = g.ejes
    lados = []
    for barra, valor in zip(g.polilineas, (3, 2, 5, 1.5, 4)):
        puntos = np.rint(barra / 2.5).astype(int)
        assert puntos[:, 1].min() == eje.lugar(valor) and puntos[:, 1].max() == eje.lugar(0)
        assert all(g.malla.tiene(f, c) for c, f in puntos)
        lados.append((puntos[:, 0].min(), puntos[:, 0].max()))
    assert all(b - a + 1 >= 3 for a, b in lados)
    assert all(c - b - 1 == 2 for (_, b), (c, _) in zip(lados, lados[1:]))


def test_40_barras_no_caben_y_avisa() -> None:
    g = _dibujar(_categorias([1.0] * 40), TipoGrafico.BARRAS)
    assert g.malla is None
    assert "demasiadas categorías" in g.avisos[-1] and "grupe categorías" in g.avisos[-1]
    g = _dibujar(_categorias([1.0] * 18), TipoGrafico.BARRAS)
    assert g.malla is None and "barras horizontales" in g.avisos[-1]
    assert _dibujar(_categorias([1.0] * 18), TipoGrafico.BARRAS_HORIZONTALES).malla is not None


def test_barras_agrupadas_con_negativos() -> None:
    for tipo in (TipoGrafico.BARRAS, TipoGrafico.BARRAS_HORIZONTALES):
        g = _dibujar("d;A;B\nx;3;-7\ny;0;1", tipo)
        assert g.malla is not None and len(g.claves) == 2
        assert [r.nombre for r in g.regiones] == ["A", "B", "B"]
        assert len({r.trama for r in g.regiones}) == 2
        assert any("y (A)" in a for a in g.avisos)  # la barra de valor 0
        textos = como_texto(redactar_grafico(g))
        assert "Rayado horizontal: A, barra 1" in textos
        assert "Punteado disperso: B, barra 2" in textos


def test_reparto_deja_4_puntos_entre_grupos_y_sitio_a_las_claves() -> None:
    assert repartir(3, 2, 63, 2).hueco == 4
    largo = repartir(30, 1, 250, 5)
    assert largo.grupo + largo.hueco >= 7


def test_eje_con_15_marcas_como_mucho() -> None:
    for mayor in (1, 7, 19, 130, 2.6e6, 0.004):
        (eje,) = _dibujar(_categorias([mayor, mayor / 2]), TipoGrafico.BARRAS).ejes
        assert eje.minimo == 0 and eje.maximo >= mayor
        assert round(eje.maximo / eje.paso) + 1 <= 15


def test_histograma() -> None:
    g = _dibujar("\n".join(map(str, range(50))), TipoGrafico.HISTOGRAMA)
    assert g.intervalos is not None and len(g.intervalos.cuentas) == 7
    lados = [np.rint(b[:, 0] / 2.5).astype(int) for b in g.polilineas]
    assert all(a.max() == b.min() for a, b in zip(lados, lados[1:]))
    assert g.ejes[0].paso == 1
    g = _dibujar("1\n2\n3", TipoGrafico.HISTOGRAMA, intervalos=60)
    assert g.malla is None and "demasiados intervalos" in g.avisos[-1]
    assert _dibujar("rojo\nazul", TipoGrafico.HISTOGRAMA).malla is None


def test_sectores_suman_100() -> None:
    g = _dibujar("A;50\nB;30\nC;20", TipoGrafico.SECTORES)
    assert g.malla is not None and not g.avisos
    radio = np.hypot(*(g.polilineas[0] - g.polilineas[1][0]).T)
    assert np.allclose(radio, radio[0])
    partes = np.array([r.area_cm2 for r in g.regiones])
    assert partes / partes.sum() == pytest.approx([0.5, 0.3, 0.2], abs=1e-3)
    assert partes.sum() == pytest.approx(np.pi * (radio[0] / 10) ** 2, rel=1e-3)
    frases = next(s for s in redactar_grafico(g) if s.titulo == "Sectores").frases
    assert frases == (
        "A: 50, 50 por ciento", "B: 30, 30 por ciento", "C: 20, 20 por ciento")


def test_sector_del_3_por_ciento_propuesto_para_otros() -> None:
    texto = "A;50\nB;30\nC;17\nD;3"
    g = _dibujar(texto, TipoGrafico.SECTORES)
    assert g.para_otros == ("D",) and any("«Otros»: D." in a for a in g.avisos)
    assert len(g.claves) == 4 and g.malla is not None
    g = _dibujar(texto + "\nE;2", TipoGrafico.SECTORES, agrupar_otros=True)
    assert g.dibujados.categorias == ("A", "B", "C", "Otros")
    assert g.dibujados.series[0].valores[-1] == 5 and g.en_otros == ("D", "E")
    assert "Altres: 5, 4,9 per cent" in como_texto(redactar_grafico(g, contenido("ca")))


def test_sectores_que_no_se_pueden_dibujar() -> None:
    g = _dibujar("A;5\nB;-1", TipoGrafico.SECTORES)
    assert g.malla is None and "valores negativos: B" in g.avisos[-1]
    assert _dibujar("A;0\nB;0", TipoGrafico.SECTORES).malla is None
    ocho = _categorias([10.0] * 8)
    g = _dibujar(ocho, TipoGrafico.SECTORES)
    assert g.malla is None and len(g.para_otros) == 3
    g = _dibujar(ocho, TipoGrafico.SECTORES, agrupar_otros=True)
    assert g.malla is not None and len(g.claves) == 6


def test_un_solo_sector_y_categorias_a_cero() -> None:
    g = _dibujar("A;5\nB;0", TipoGrafico.SECTORES)
    assert len(g.polilineas) == len(g.claves) == 1
    assert any("valen 0: B" in a for a in g.avisos)


def test_lineas() -> None:
    g = _dibujar("x;v;w\na;1;4\nb;3;2\nc;2;3\nd;5;1", TipoGrafico.LINEAS)
    assert g.malla is not None
    assert [c.texto for c in g.claves] == list("abcdef")
    for fila, columna in g.simbolos:
        assert g.malla.matriz[fila - 1:fila + 2, columna - 1:columna + 2].all()
    assert len(g.simbolos) == 8
    textos = como_texto(redactar_grafico(g))
    assert "Línea discontinua: w" in textos and "f: w" in textos
    assert _dibujar("a;1", TipoGrafico.LINEAS).malla is None
    assert "demasiadas" in _dibujar(_categorias([1.0] * 40), TipoGrafico.LINEAS).avisos[-1]


def test_dispersion() -> None:
    g = _dibujar("1;2\n2;3\n2,01;3\n5;-4\n2;3", TipoGrafico.DISPERSION)
    assert g.malla is not None and len(g.simbolos) == 5
    assert any(a.endswith(": 3.") for a in g.avisos)
    x, y = g.ejes
    assert (y.lugar(-4), x.lugar(5)) == g.simbolos[3]
    assert _dibujar("a;1\nb;2", TipoGrafico.DISPERSION).malla is None


def test_categorias_contadas() -> None:
    g = _dibujar("rojo\nazul\nrojo", TipoGrafico.BARRAS)
    assert g.dibujados.categorias == ("rojo", "azul")
    assert g.ejes[0].paso == 1
    assert "rojo: 2, 66,7 por ciento" in como_texto(redactar_grafico(g))


def test_pagina_pequena_y_otras_distancias() -> None:
    pequena = Pagina(130.0, 120.0, 2.5, 20.0, 20.0, 20.0, 20.0)
    assert "demasiado pequeña" in _dibujar(CINCO, TipoGrafico.BARRAS, pequena).avisos[-1]
    for distancia in (2.0, 1.6):
        pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
        for tipo in (TipoGrafico.BARRAS, TipoGrafico.BARRAS_HORIZONTALES, TipoGrafico.LINEAS):
            g = _dibujar(CINCO, tipo, pagina)
            assert g.malla is not None and not g.avisos
            assert "Rombos, en orden: Lunes; Martes" in como_texto(redactar_grafico(g))


# Informe

def test_informe_en_los_dos_idiomas() -> None:
    g = _dibujar("-1\n2\n2", TipoGrafico.HISTOGRAMA)
    castellano = como_texto(redactar_grafico(g))
    for frase in ("Media: 1", "Moda: 2", "Mínimo: menos 1", "método lineal", "menos 1; 2; 2"):
        assert frase in castellano
    assert "Mitjana: 1" in como_texto(redactar_grafico(g, contenido("ca")))
    assert "menos 1; 2; 2" not in como_texto(redactar_grafico(g, con_tabla=False))


@pytest.mark.parametrize(("tabla", "idioma"), [
    (Tabla.ESPANOL, CASTELLANO), (Tabla.CATALAN, contenido("ca"))])
def test_textos_con_signos_de_la_tabla(tabla: Tabla, idioma: Contenido) -> None:
    """Un signo que no está en la tabla saldría como un código con «\\x»."""
    traductor = Traductor()
    codigo = traductor.a_braille("\u4e2d", tabla)[:2]
    for frase in map(idioma.t, TEXTOS.values()):
        mascaras = traductor.a_braille(frase.replace("{", "").replace("}", ""), tabla)
        pares = {tuple(mascaras[i:i + 2]) for i in range(len(mascaras))}
        assert tuple(codigo) not in pares, frase


@pytest.mark.parametrize("tipo", TipoGrafico)
def test_paginas_por_el_decodificador(tipo: TipoGrafico) -> None:
    g = _dibujar("x;y\n1;2\n2;5\n3;4", tipo)
    paginas = componer_grafico(g, Tabla.CATALAN)
    assert isinstance(paginas[-1], PaginaGrafica)
    trabajo = decodificar(generar_documento(paginas, PAGINA))
    assert (trabajo.a_paginas(PAGINA)[-1].malla.matriz == g.malla.matriz).all()


def test_sin_dibujo_solo_hay_texto() -> None:
    g = _dibujar(_categorias([1.0] * 40), TipoGrafico.BARRAS)
    paginas = componer_grafico(g, Tabla.ESPANOL)
    assert paginas and not any(isinstance(p, PaginaGrafica) for p in paginas)
    assert "página siguiente" not in como_texto(redactar_grafico(g))
