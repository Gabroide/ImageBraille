"""Figuras: triángulos, polígonos, curvas, marcas, escala real, claves, rellenos e informe."""

from dataclasses import replace

import numpy as np
import pytest
from sympy import Integer, Rational, pi, sqrt

from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.i18n import contenido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.funciones.informe import como_texto
from imabraille.nucleo.geometria.elementos import (
    Angulo, Circular, Elipse, Lineal, Poligono, Punto, TipoCircular, TipoLinea, TipoPoligono,
)
from imabraille.nucleo.geometria.exactos import ErrorGeometria
from imabraille.nucleo.geometria.figura import Figura, FiguraTactil, dibujar_figura
from imabraille.nucleo.geometria.informe import componer_figura, redactar_figura
from imabraille.nucleo.geometria.poligonos import (
    Sitio, cuadrado, paralelogramo, rectangulo, regular, rombo, rombo_por_diagonales, trapecio,
    triangulo,
)
from imabraille.nucleo.geometria.propiedades import Medida, propiedades
from imabraille.nucleo.geometria.textos import TEXTOS
from imabraille.nucleo.geometria.triangulos import (
    angulo_lado_angulo, lado_angulo_lado, lado_lado_angulo, lado_lado_lado,
)
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Trama

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
ABC = Sitio(nombres="ABC")
SEGMENTO = TipoLinea.SEGMENTO


def _medida(elemento, medida: Medida, de: str = ""):
    """Valor exacto o, si no lo hay, aproximado."""
    valor = next(p.valor for p in propiedades(elemento) if (p.medida, p.de) == (medida, de))
    return valor.exacto if valor.es_exacto else valor.aproximado


def _dibujar(*elementos, pagina: Pagina = PAGINA, **opciones) -> FiguraTactil:
    return dibujar_figura(Figura(elementos, **opciones), pagina)


def _puntos(dibujo: FiguraTactil) -> set[tuple[int, int]]:
    return {(int(f), int(c)) for f, c in np.argwhere(dibujo.malla.matriz)}


def _punto(dibujo: FiguraTactil, x: float, y: float) -> tuple[int, int]:
    return dibujo.escala.a_punto(x, y, dibujo.malla)


# Triángulos

def test_triangulo_3_4_5() -> None:
    t = triangulo(lado_lado_lado(3, 4, 5), ABC)
    assert _medida(t, Medida.ANGULO, "C") == 90
    assert _medida(t, Medida.ANGULO, "A") == pytest.approx(36.8698976, abs=1e-6)
    assert [_medida(t, Medida.LADO, lado) for lado in ("AB", "BC", "CA")] == [5, 3, 4]
    assert _medida(t, Medida.AREA) == 6
    assert _medida(t, Medida.PERIMETRO) == 12


def test_lados_que_no_forman_triangulo() -> None:
    with pytest.raises(ErrorGeometria) as error:
        lado_lado_lado(2, 3, 7)
    assert str(error.value) == (
        "Con esos lados no existe el triángulo: 2 + 3 no es mayor que 7")
    with pytest.raises(ErrorGeometria):
        lado_lado_lado(2, 3, 5)


def test_caso_ambiguo() -> None:
    agudo, obtuso = lado_lado_angulo(3, 4, 30)
    for medidas in (agudo, obtuso):
        a, b, c = map(float, medidas.lados)
        assert (a, b) == (3, 4)
        assert a**2 == pytest.approx(b**2 + c**2 - 2 * b * c * np.cos(np.pi / 6))
        assert float(sum(medidas.angulos)) == pytest.approx(180)
    assert float(agudo.angulos[1]) < 90 < float(obtuso.angulos[1])


@pytest.mark.parametrize(
    ("a", "b", "angulo", "soluciones"), [(2, 4, 30, 1), (5, 4, 30, 1), (4, 4, 30, 1), (6, 4, 100, 1)])
def test_lado_lado_angulo_con_una_solucion(a: int, b: int, angulo: int, soluciones: int) -> None:
    assert len(lado_lado_angulo(a, b, angulo)) == soluciones


@pytest.mark.parametrize(("a", "b", "angulo"), [(1, 4, 30), (4, 4, 90), (3, 4, 100)])
def test_lado_lado_angulo_sin_solucion(a: int, b: int, angulo: int) -> None:
    with pytest.raises(ErrorGeometria, match="no existe el triángulo"):
        lado_lado_angulo(a, b, angulo)


def test_otras_formas_de_definir_un_triangulo() -> None:
    uno = lado_angulo_lado(3, 60, 3)
    assert uno.lados == (3, 3, 3) and uno.angulos == (60, 60, 60)
    otro = angulo_lado_angulo(45, 2, 45)
    assert otro.lados == (sqrt(2), sqrt(2), 2) and otro.angulos[2] == 90
    assert otro.area == 1
    with pytest.raises(ErrorGeometria, match="no es menor que 180"):
        angulo_lado_angulo(100, 2, 80)


# Polígonos y curvas

def test_hexagono_regular() -> None:
    hexagono = regular(6, lado=2)
    assert _medida(hexagono, Medida.PERIMETRO) == 12
    assert _medida(hexagono, Medida.AREA) == 6 * sqrt(3)
    assert _medida(hexagono, Medida.ANGULOS) == 120
    assert _medida(regular(6, radio=2), Medida.LADOS) == 2


def test_regulares_sin_vertices_exactos() -> None:
    assert _medida(regular(8, lado=2), Medida.AREA) == 8 + 8 * sqrt(2)
    poligono = regular(7, lado=2)
    assert _medida(poligono, Medida.PERIMETRO) == 14
    n = 7
    assert _medida(poligono, Medida.AREA) == pytest.approx(n / np.tan(np.pi / n))


def test_las_medidas_siguen_exactas_al_girar() -> None:
    figura = rombo(5, 35, Sitio(Punto(1, 2), 17))
    assert _medida(figura, Medida.PERIMETRO) == 20
    assert _medida(figura, Medida.ANGULO, "1") == 35


def test_cuadrilateros() -> None:
    assert _medida(rectangulo(4, 3), Medida.AREA) == 12
    assert _medida(cuadrado(3), Medida.PERIMETRO) == 12
    assert _medida(paralelogramo(5, 4, 30), Medida.AREA) == 10
    assert _medida(rombo_por_diagonales(6, 8), Medida.LADOS) == 5
    recto = trapecio(6, 3, 4, 0)
    assert _medida(recto, Medida.AREA) == 18
    assert _medida(recto, Medida.ANGULO, "1") == 90
    isosceles = trapecio(6, 3, 4)
    assert _medida(isosceles, Medida.LADO, "2") == _medida(isosceles, Medida.LADO, "4")
    with pytest.raises(ErrorGeometria, match="debe ser mayor que la base menor"):
        trapecio(3, 6, 4)


def _poligono(*vertices: tuple[int, int], **campos) -> Poligono:
    return Poligono(TipoPoligono.POLIGONO, tuple(Punto(x, y) for x, y in vertices), **campos)


def test_poligonos_por_sus_vertices() -> None:
    concavo = _poligono((0, 0), (4, 0), (4, 4), (2, 1))
    assert _medida(concavo, Medida.AREA) == 6
    assert _medida(concavo, Medida.ANGULO, "4") > 180
    assert float(sum(concavo.angulos)) == pytest.approx(360)
    horario = _poligono((0, 0), (0, 3), (4, 0))
    assert _medida(horario, Medida.ANGULO, "1") == 90


@pytest.mark.parametrize(("vertices", "mensaje"), [
    (((0, 0), (1, 1)), "al menos 3"),
    (((0, 0), (1, 1), (2, 2)), "alineados"),
    (((0, 0), (4, 4), (4, 0), (0, 4)), "se cruzan"),
    (((0, 0), (4, 0), (2, 0), (2, 3)), "se cruzan"),
    (((0, 0), (0, 0), (1, 3)), "mismo punto"),
])
def test_poligonos_no_validos(vertices: tuple, mensaje: str) -> None:
    with pytest.raises(ErrorGeometria, match=mensaje):
        _poligono(*vertices)


def test_sector_y_arco() -> None:
    sector = Circular(TipoCircular.SECTOR, Punto(0, 0), 2, 0, 90)
    assert _medida(sector, Medida.AREA) == pi
    assert _medida(sector, Medida.PERIMETRO) == pi + 4
    # De 270 a 90 grados pasa por el 0.
    assert Circular(TipoCircular.ARCO, Punto(0, 0), 2, 270, 90).amplitud == 180
    with pytest.raises(ErrorGeometria, match="distintos"):
        Circular(TipoCircular.ARCO, Punto(0, 0), 2, 0, 360)


def test_circunferencia_por_tres_puntos() -> None:
    puntos = Punto(0, 0), Punto(4, 0), Punto(0, 3)
    circulo = Circular.por_tres_puntos(TipoCircular.CIRCULO, *puntos)
    assert circulo.centro.xy == (2, Rational(3, 2)) and circulo.radio == Rational(5, 2)
    with pytest.raises(ErrorGeometria, match="alineados"):
        Circular.por_tres_puntos(
            TipoCircular.CIRCULO, Punto(0, 0), Punto(1, 1), Punto(3, 3))


def test_elipse() -> None:
    elipse = Elipse(Punto(0, 0), 3, 2, 30)
    assert _medida(elipse, Medida.AREA) == 6 * pi
    assert _medida(elipse, Medida.PERIMETRO) == pytest.approx(15.8654, abs=1e-3)
    assert _medida(Elipse(Punto(0, 0), 2, 2), Medida.PERIMETRO) == 4 * pi


def test_lineas_y_angulos() -> None:
    segmento = Lineal.con_direccion(SEGMENTO, Punto(1, 1), 37, 5)
    assert _medida(segmento, Medida.LONGITUD) == 5
    assert float(segmento.fin.x) == pytest.approx(1 + 5 * np.cos(np.radians(37)))
    angulo = Angulo(Punto(0, 0), Punto(1, 0), Punto(1, sqrt(3)))
    assert angulo.grados == 60 and not angulo.recto
    with pytest.raises(ErrorGeometria, match="distintos"):
        Lineal(SEGMENTO, Punto(1, 1), Punto(1, 1))
    with pytest.raises(ErrorGeometria, match="misma dirección"):
        Angulo(Punto(0, 0), Punto(1, 0), Punto(2, 0))


def test_datos_no_validos() -> None:
    with pytest.raises(ErrorGeometria, match="Radio: debe ser mayor que 0"):
        Circular(TipoCircular.CIRCULO, Punto(0, 0), 0)
    with pytest.raises(ErrorGeometria, match="número real"):
        Punto(sqrt(-1), 0)
    with pytest.raises(ErrorGeometria, match="no es recto"):
        replace(triangulo(lado_lado_lado(3, 4, 5), ABC), rectos=(0,))
    with pytest.raises(ErrorGeometria, match="círculo o un sector"):
        Circular(TipoCircular.ARCO, Punto(0, 0), 1, 0, 90, trama=Trama.DENSO)
    with pytest.raises(ErrorGeometria, match="ningún elemento"):
        Figura(())


# Dibujo

@pytest.mark.parametrize("distancia", [1.6, 2.0, 2.5])
@pytest.mark.parametrize("grados", [0, 90, 37])
def test_escala_real(distancia: float, grados: int) -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=distancia)
    segmento = Lineal.con_direccion(SEGMENTO, Punto(0, 0), grados, 5)
    dibujo = _dibujar(segmento, pagina=pagina, mm_por_unidad=10)
    puntos = np.argwhere(dibujo.malla.matriz)
    mide = np.hypot(*(puntos.max(axis=0) - puntos.min(axis=0))) * distancia
    assert mide == pytest.approx(50, abs=distancia)
    assert any("redondean las posiciones" in a for a in dibujo.avisos)


def test_escala_real_que_no_cabe() -> None:
    segmento = Lineal(SEGMENTO, Punto(0, 0), Punto(50, 0))
    with pytest.raises(ErrorGeometria, match="Use como mucho 3,1 mm por unidad"):
        _dibujar(segmento, mm_por_unidad=10)
    _dibujar(segmento, mm_por_unidad=3.1)


def test_escala_ajustada_y_proporciones() -> None:
    dibujo = _dibujar(cuadrado(1))
    filas, columnas = np.ptp(np.argwhere(dibujo.malla.matriz), axis=0)
    assert abs(filas - columnas) <= 1
    assert columnas > 0.75 * dibujo.malla.columnas


def test_marca_de_angulo_recto() -> None:
    base = rectangulo(4, 3)
    sin_marca, con_marca = (_dibujar(replace(base, rectos=r)) for r in ((), (0,)))
    f, c = _punto(con_marca, 0, 0)  # abajo a la izquierda
    esperada = {(f - 3, c + 1), (f - 3, c + 2), (f - 3, c + 3), (f - 2, c + 3), (f - 1, c + 3)}
    assert _puntos(con_marca) - _puntos(sin_marca) == esperada


def test_angulo_recto_en_el_vertice_c() -> None:
    base = triangulo(lado_lado_lado(3, 4, 5))
    sin_marca, con_marca = (_dibujar(replace(base, rectos=r)) for r in ((), (2,)))
    nuevos = _puntos(con_marca) - _puntos(sin_marca)
    vertice = _punto(con_marca, 3.2, 2.4)
    assert nuevos
    assert all(max(abs(f - vertice[0]), abs(c - vertice[1])) <= 5 for f, c in nuevos)
    assert all(f > vertice[0] for f, _ in nuevos)  # dentro del triángulo


def test_marcas_de_lados_iguales_y_paralelos() -> None:
    base = rectangulo(4, 3)
    sin_marca = _puntos(_dibujar(base))
    dibujo = _dibujar(replace(base, iguales=(2, 0, 2, 0)))
    fila = _punto(dibujo, 0, 0)[0]
    abajo = sorted(p for p in _puntos(dibujo) - sin_marca if abs(p[0] - fila) <= 1)
    columnas = sorted({c for _, c in abajo})
    assert len(abajo) == 4 and columnas[1] - columnas[0] == 3
    flechas = _dibujar(replace(base, paralelos=(0, 2)))
    assert len(_puntos(flechas) - sin_marca) == 8
    assert not flechas.avisos


def test_avisos_de_marcas() -> None:
    base = rectangulo(4, 3)
    assert any("no miden lo mismo" in a for a in _dibujar(replace(base, iguales=(1,) * 4)).avisos)
    assert any("no hay otro" in a for a in _dibujar(replace(base, paralelos=(0, 1))).avisos)
    pequeno = _dibujar(replace(cuadrado(Rational(1, 2)), iguales=(1,) * 4), mm_por_unidad=10)
    assert any("Miden menos de 10 mm" in a for a in pequeno.avisos)
    assert any("no caben" in a for a in pequeno.avisos)


def test_angulo_marcado_con_arco() -> None:
    lados = Punto(0, 0), Punto(4, 0), Punto(0, 4)
    agudo = Angulo(lados[0], lados[1], Punto(4, 4), con_lados=True)
    dibujo = _dibujar(agudo)
    f, c = _punto(dibujo, 0, 0)
    angulo = np.pi / 8
    radio = max(8.0, 3 * 2.5 / (2 * angulo)) / 2.5
    cerca = (f - radio * np.sin(angulo), c + radio * np.cos(angulo))
    assert any(np.hypot(p[0] - cerca[0], p[1] - cerca[1]) <= 1 for p in _puntos(dibujo))
    # Sin sus lados, un ángulo recto es solo el cuadrado.
    assert dibujar_figura(Figura((Angulo(*lados),)), PAGINA).malla.contar() == 7


def test_recta_y_semirrecta_llegan_al_borde_con_flecha() -> None:
    p, q = Punto(0, 0), Punto(2, 0)
    recta, semirrecta, segmento = (_dibujar(Lineal(t, p, q)) for t in (
        TipoLinea.RECTA, TipoLinea.SEMIRRECTA, SEGMENTO))
    fila, inicio = _punto(semirrecta, 0, 0)
    for dibujo, flechas in ((recta, 2), (semirrecta, 1), (segmento, 0)):
        fuera = [p for p in _puntos(dibujo) if p[0] != _punto(dibujo, 0, 0)[0]]
        assert len(fuera) == 4 * flechas
    assert min(c for f, c in _puntos(semirrecta) if f == fila) == inicio
    assert min(c for _, c in _puntos(recta)) < _punto(recta, 0, 0)[1]


def test_dos_elementos_con_el_mismo_lado_lo_dibujan_igual() -> None:
    t = triangulo(lado_lado_lado(3, 4, 5), ABC)
    lado = Lineal(SEGMENTO, t.vertices[2], t.vertices[1])
    assert _puntos(_dibujar(t)) == _puntos(_dibujar(t, lado))


def test_circunferencia_redonda_y_centro() -> None:
    circulo = Circular(TipoCircular.CIRCUNFERENCIA, Punto(0, 0), 1)
    dibujo = _dibujar(circulo)
    f, c = _punto(dibujo, 0, 0)
    radios = [np.hypot(p[0] - f, p[1] - c) for p in _puntos(dibujo)]
    assert max(radios) - min(radios) < 2.5
    marcado = _dibujar(replace(circulo, marcar_centro=True))
    assert len(_puntos(marcado) - _puntos(dibujo)) == 5


def test_ejes_con_el_origen_en_su_sitio() -> None:
    dibujo = _dibujar(_poligono((1, 1), (4, 1), (1, 5)), ejes=True)
    fila, columna = _punto(dibujo, 0, 0)
    assert all(dibujo.malla.tiene(fila, c) for c in range(columna, dibujo.malla.columnas))
    assert all(dibujo.malla.tiene(f, columna) for f in range(fila))


# Claves, rellenos e informe

def test_claves_de_los_vertices() -> None:
    t = triangulo(lado_lado_lado(3, 4, 5), ABC)
    altura = Lineal(SEGMENTO, t.vertices[2], Punto(Rational(16, 5), 0, "H"))
    dibujo = _dibujar(t, altura)
    assert [(c.clave, c.que, c.nombre) for c in dibujo.claves] == [
        ("a", "vertice", "A"), ("b", "vertice", "B"), ("c", "vertice", "C"), ("d", "punto", "H")]
    texto = como_texto(redactar_figura(dibujo))
    assert "a: vértice A\nb: vértice B\nc: vértice C\nd: punto H" in texto
    otra = _dibujar(t, pagina=Pagina.desde_formato("A4", distancia_mm=2.0))
    assert "De arriba abajo y de izquierda a derecha: vértice C, vértice" in como_texto(
        redactar_figura(otra))


def test_nombre_en_dos_sitios() -> None:
    dibujo = _dibujar(Punto(0, 0, "A"), Punto(3, 3, "A"))
    assert "Nombres que están en más de un sitio: A." in dibujo.avisos


def test_rellenos() -> None:
    figura = replace(rectangulo(4, 3), trama=Trama.HORIZONTAL)
    dibujo = _dibujar(figura)
    assert len(_puntos(dibujo)) > len(_puntos(_dibujar(rectangulo(4, 3)))) + 100
    assert "Rayado horizontal: rectángulo." in como_texto(redactar_figura(dibujo))
    circulo = Circular(TipoCircular.CIRCULO, Punto(2, 1), 1, trama=Trama.VERTICAL)
    assert any("se mezclan" in a for a in _dibujar(figura, circulo).avisos)
    vecino = replace(rectangulo(4, 3, Sitio(Punto(4, 0))), trama=Trama.VERTICAL)
    assert not any("se mezclan" in a for a in _dibujar(figura, vecino).avisos)


def test_elementos_demasiado_juntos() -> None:
    segmentos = [
        Lineal(SEGMENTO, Punto(0, y), Punto(10, y)) for y in (Integer(0), Rational(1, 2))]
    dibujo = _dibujar(*segmentos, mm_por_unidad=10)
    assert any(a.startswith("Demasiado juntos") for a in dibujo.avisos)


def test_informe_en_los_dos_idiomas() -> None:
    t = replace(triangulo(lado_lado_lado(3, 4, 5), ABC), rectos=(2,))
    dibujo = _dibujar(t, mm_por_unidad=10)
    castellano = como_texto(redactar_figura(dibujo))
    for frase in (
        "Triángulo ABC", "Ángulo C: 90 grados.", "Área: 6.", "Ángulo recto marcado: C.",
        "1 unidad mide 10 milímetros en el papel.", "Se puede medir con regla",
    ):
        assert frase in castellano
    catalan = como_texto(redactar_figura(dibujo, contenido("ca")))
    for frase in ("Costat AB: 5.", "Àrea: 6.", "a: vèrtex A", "1 unitat mesura 10 mil·límetres"):
        assert frase in catalan


def test_textos_en_catalan_solo_con_letras_de_su_tabla() -> None:
    assert not {c for es in TEXTOS.values() for c in contenido("ca").t(es).lower()} & set("áñº#")


@pytest.mark.parametrize("tabla", list(Tabla))
def test_paginas_hasta_la_impresora(tabla: Tabla) -> None:
    dibujo = _dibujar(triangulo(lado_lado_lado(3, 4, 5), ABC))
    paginas = componer_figura(dibujo, tabla)
    assert isinstance(paginas[-1], PaginaGrafica) and len(paginas) >= 2
    assert decodificar(generar_documento(paginas, PAGINA)).paginas
