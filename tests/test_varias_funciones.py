"""Gráfica con varias funciones: cortes, estilos, claves, regiones, ventana, informe y prueba."""

import math
from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from sympy import Integer, pi, sqrt

from imabraille.i18n import CASTELLANO, contenido
from imabraille.__main__ import main
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.prueba_estilos import prueba_estilos
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.funciones.cortes import CortesPar, hallar_cortes
from imabraille.nucleo.funciones.estilos import PATRONES, aplicar_patron
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.grafica import GraficaTactil, OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.informe import redactar_cortes
from imabraille.nucleo.funciones.modelo import Curva, ErrorFuncion, Estilo, Funcion, Grafica
from imabraille.nucleo.funciones.numeros import Valor, valor_exacto
from imabraille.nucleo.funciones.notacion import CON_PALABRAS
from imabraille.nucleo.funciones.paginas import componer, textos_grafica
from imabraille.nucleo.funciones.puntos import ClasePunto
from imabraille.nucleo.funciones.regiones import (
    RegionFuncion, TipoRegion, crear_regiones, region_entre_cortes,
)
from imabraille.nucleo.funciones.resultados import Estudio
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.ventana import (
    comprobar_ventana, crear_ventana, ventana_automatica,
)
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.orden_grafica import leer_tramo

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
ES, CA = CASTELLANO, contenido("ca")
RANGO = (-6.0, 6.0, -6.0, 6.0)
PARABOLA_Y_RECTA = ("x^2", "x+2")


def modelo(*expresiones: str) -> Grafica:
    """Los tramos de cada función, separados por una barra."""
    return Grafica.de(*(
        Funcion(tuple(leer_tramo(t) for t in e.split("|"))) for e in expresiones))


@cache
def estudios(*expresiones: str) -> tuple[Estudio, ...]:
    return tuple(estudiar(c.funcion) for c in modelo(*expresiones).curvas)


def grafica(
    *expresiones: str, rango: tuple[float, ...] = RANGO, pagina: Pagina = PAGINA,
    regiones: tuple[RegionFuncion, ...] = (), **opciones: object,
) -> GraficaTactil:
    return dibujar(
        modelo(*expresiones), estudios(*expresiones), crear_ventana(*rango, pagina),
        OpcionesGrafica(**opciones), pagina, regiones)


def lugares(par: CortesPar) -> list[tuple[float, float]]:
    return [(p.x.aproximado, p.y.aproximado) for p in par.puntos]


def n(valor: int) -> Valor:
    return valor_exacto(Integer(valor))


# Modelo.
def test_claves_y_estilos() -> None:
    g = modelo("x", "x^2", "1")
    assert [(c.clave, c.estilo) for c in g.curvas] == list(zip("abc", Estilo))
    una = modelo("x")
    assert una.curvas[0].clave == "f" and not una.varias


def test_graficas_no_validas() -> None:
    f, h = (c.funcion for c in modelo("x", "x^2").curvas)
    for curvas in (
        (), (Curva(f), Curva(h)), (Curva(f), Curva(f, Estilo.PUNTEADA)),
        (Curva(f), Curva(Funcion(h.tramos, "ab"), Estilo.PUNTEADA)),
    ):
        with pytest.raises(ErrorFuncion):
            Grafica(curvas)
    with pytest.raises(ErrorFuncion, match="entre 1 y 3"):
        modelo("1", "2", "3", "4")


# Cortes.
def test_cortes_de_parabola_y_recta() -> None:
    (par,) = hallar_cortes(modelo(*PARABOLA_Y_RECTA))
    assert lugares(par) == [(-1, 1), (2, 4)]
    assert par.completo and all(p.x.es_exacto and p.y.es_exacto for p in par.puntos)


def test_cortes_de_seno_y_coseno() -> None:
    (par,) = hallar_cortes(modelo("sen(x)", "cos(x)"), 0, 2 * math.pi)
    assert [p.x.exacto for p in par.puntos] == [pi / 4, 5 * pi / 4]
    assert par.puntos[0].y.exacto == sqrt(2) / 2


@pytest.mark.parametrize("uno, otro, esperados", [
    ("raiz(x)", "x", [(0, 0), (1, 1)]),  # el primero, en el borde del dominio
    ("1/x", "x", [(-1, -1), (1, 1)]),
    ("x^2", "2x-1", [(1, 1)]),  # tangentes
    ("x^2", "x-3", []),
    ("tan(x)", "x", [(-4.4934, -4.4934), (0, 0), (4.4934, 4.4934)]),  # no en las asíntotas
    ("x^2 si x<=1|3 si x>1", "x si x<1|2x+1 si x>=1", [(0, 0)]),
    ("x si x<1", "2x-1", []),  # en el límite excluido
    ("x si x<=1", "2x-1", [(1, 1)]),
])
def test_cortes(uno: str, otro: str, esperados: list[tuple[float, float]]) -> None:
    (par,) = hallar_cortes(modelo(uno, otro), -5, 5)
    assert np.allclose(np.reshape(lugares(par), (-1, 2)), np.reshape(esperados, (-1, 2)), atol=1e-4)


def test_cortes_en_los_bordes_de_la_ventana() -> None:
    (par,) = hallar_cortes(modelo("sen(x)", "0"), 0, 2 * math.pi)
    assert np.allclose(lugares(par), [(0, 0), (math.pi, 0), (2 * math.pi, 0)])
    assert all(p.y.aproximado == 0 for p in par.puntos)


def test_funciones_que_coinciden() -> None:
    (par,) = hallar_cortes(modelo("abs(x)", "x"), -5, 5)
    (igual,) = par.coincidencias
    assert (igual.inferior.aproximado, igual.superior.aproximado) == (0, 5) and not par.puntos
    frase = "Las funciones a y b coinciden desde x igual a 0 hasta x igual a 5."
    assert redactar_cortes([par]).frases == (frase,)


# Estilos.
def largos(recorrido: list[tuple[int, int]], dibujados: list[tuple[int, int]]) -> list[int]:
    """Puntos seguidos de cada raya."""
    encendido = np.isin(range(len(recorrido)), [recorrido.index(p) for p in dibujados])
    cambios = np.flatnonzero(np.diff(np.concatenate([[0], encendido.astype(int), [0]])))
    return [b - a for a, b in zip(cambios[::2].tolist(), cambios[1::2].tolist())]


@pytest.mark.parametrize("pendiente", [0, 0.3, 1, 3, 20])
def test_el_patron_no_depende_de_la_pendiente(pendiente: float) -> None:
    malla = MallaPuntos(PAGINA)
    largo = 150 / math.hypot(1, pendiente)
    recta = np.array([[0.0, 0.0], [largo, largo * pendiente]])
    recorrido = recorrido_de_mm(recta, malla)
    rayas = aplicar_patron(recorrido, PATRONES[Estilo.DISCONTINUA])
    assert set(largos(recorrido, rayas)[:-1]) == {4}
    puntos = aplicar_patron(recorrido, PATRONES[Estilo.PUNTEADA])
    assert puntos == recorrido[::2]
    assert aplicar_patron(recorrido, PATRONES[Estilo.CONTINUA]) == recorrido


@pytest.mark.parametrize("con_simbolo, tapado", [(False, 0), (True, 2)])
def test_el_cruce_se_dibuja_continuo(con_simbolo: bool, tapado: int) -> None:
    g = grafica("x", "1-x", puntos_notables=con_simbolo)
    fila, columna = g.escala.a_punto(0.5, 0.5, g.malla)
    for trozo in g.curva:
        for f, c in recorrido_de_mm(trozo, g.malla):
            if tapado < max(abs(f - fila), abs(c - columna)) <= tapado + 3:
                assert g.malla.tiene(f, c)
    # Lejos del cruce, la segunda tiene huecos.
    segunda = recorrido_de_mm(g.curva[1], g.malla)
    assert not all(g.malla.tiene(f, c) for f, c in segunda)
    assert bool(g.puntos) == con_simbolo


def test_corte_marcado_una_vez_para_todas() -> None:
    g = grafica("x", "2x", "-x")
    (punto,) = [p for p in g.puntos if ClasePunto.CORTE in p.clases]
    assert punto.claves == ("a", "b", "c")
    assert all(p.dibujado for p in g.puntos) and not any("sin símbolo" in a for a in g.avisos)


def test_claves_junto_al_extremo_derecho() -> None:
    g = grafica("x/2+3", "-x/2-3")
    assert [c.texto for c in g.claves] == ["a", "b"]
    assert all(c.columna >= g.malla.columnas - 7 for c in g.claves)
    assert grafica("x/2+3").claves == ()


def test_avisos_con_el_nombre_de_cada_curva() -> None:
    avisos = " ".join(grafica("x/2", "x/2+0.3").avisos)
    assert "La curva a y la curva b quedan demasiado juntas" in avisos
    assert any("No hay curva b" in a for a in grafica("x", "x^2+100").avisos)


# Regiones.
def en_unidades(g: GraficaTactil, region: RegionFuncion) -> list[np.ndarray]:
    """Contorno de cada parte con las coordenadas de la gráfica."""
    v, e = g.escala.ventana, g.escala
    origen = e.a_mm(np.array([0.0]), np.array([0.0]))[0]
    escala = np.array([e.mm_por_unidad_x, -e.mm_por_unidad_y])
    assert v.x_min < 0 < v.x_max
    expresiones = [c.funcion for c in g.modelo.curvas]
    partes = crear_regiones(region, g.modelo, [estudiar(f) for f in expresiones], e)
    return [(np.array(p.exterior) - origen) / escala for p in partes]


def area(contorno: np.ndarray) -> float:
    return abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in pairwise([*contorno, contorno[0]]))) / 2


def test_region_entre_dos_cortes() -> None:
    g = grafica(*PARABOLA_Y_RECTA)
    region = region_entre_cortes(g.cortes[0], 0, Trama.HORIZONTAL)
    (contorno,) = en_unidades(g, region)
    assert contorno[:, 0].min() == pytest.approx(-1) and contorno[:, 0].max() == pytest.approx(2)
    assert area(contorno) == pytest.approx(4.5, rel=1e-2)
    assert np.all(contorno[:, 1] >= contorno[:, 0] ** 2 - 1e-6)
    assert np.all(contorno[:, 1] <= contorno[:, 0] + 2 + 1e-6)
    with pytest.raises(ErrorFuncion):
        region_entre_cortes(g.cortes[0], 1, Trama.HORIZONTAL)


def test_region_recortada_a_la_ventana() -> None:
    g = grafica(*PARABOLA_Y_RECTA, rango=(-1.0, 1.0, -1.0, 2.0))
    region = RegionFuncion(TipoRegion.ENTRE, "a", Trama.DENSO, "b", n(-4), n(4))
    (contorno,) = en_unidades(g, region)
    assert np.abs(contorno[:, 0]).max() == pytest.approx(1)
    assert contorno[:, 1].max() == pytest.approx(2)
    # Bajo la recta, recortada en y = 2, menos la parábola.
    assert area(contorno) == pytest.approx(1.5 + 2 - 2 / 3, rel=1e-2)


def test_region_bajo_una_curva_y_fuera_del_dominio() -> None:
    region = RegionFuncion(TipoRegion.BAJO, "f", Trama.DENSO, desde=n(-3), hasta=n(4))
    (contorno,) = en_unidades(grafica("raiz(x)"), region)
    assert area(contorno) == pytest.approx(16 / 3, rel=1e-2)


def test_inecuaciones() -> None:
    g = grafica("x")
    encima, debajo = (
        en_unidades(g, RegionFuncion(t, "f", Trama.DENSO))
        for t in (TipoRegion.ENCIMA, TipoRegion.DEBAJO))
    for (contorno,) in (encima, debajo):
        assert area(contorno) == pytest.approx(72, rel=1e-2)
    assert np.all(encima[0][:, 1] >= encima[0][:, 0] - 1e-6)
    # En un salto, el contorno es vertical.
    g = grafica("1 si x<0|3 si x>=0")
    (contorno,) = en_unidades(g, RegionFuncion(TipoRegion.DEBAJO, "f", Trama.DENSO))
    assert area(contorno) == pytest.approx(6 * 7 + 6 * 9, rel=1e-3)


def test_trama_dentro_de_la_region() -> None:
    region = RegionFuncion(TipoRegion.ENCIMA, "a", Trama.HORIZONTAL, nombre="Solución")
    con = grafica("x/2", "-x-5", regiones=(region,))
    sin = grafica("x/2", "-x-5")
    nuevos = np.argwhere(con.malla.matriz & ~sin.malla.matriz)
    assert len(nuevos) > 100 and (nuevos[:, 0] % 3 == 0).all()
    recta = dict((c, f) for f, c in recorrido_de_mm(con.curva[0], con.malla))
    assert all(f < recta[c] for f, c in nuevos.tolist())
    # Lejos de todo lo dibujado, también de los huecos de la línea discontinua.
    curvas = [p for t in con.curva for p in recorrido_de_mm(t, con.malla)]
    lejos = np.abs(nuevos[:, None] - np.array(curvas)[None]).max(axis=2).min()
    assert lejos > 2


def test_region_que_no_se_ve() -> None:
    region = RegionFuncion(TipoRegion.BAJO, "f", Trama.DENSO, desde=n(20), hasta=n(30))
    assert any("queda fuera de la ventana" in a for a in grafica("x", regiones=(region,)).avisos)


@pytest.mark.parametrize("tipo, datos", [
    (TipoRegion.BAJO, {}),
    (TipoRegion.BAJO, {"desde": n(2), "hasta": n(1)}),
    (TipoRegion.ENTRE, {"desde": n(0), "hasta": n(1)}),
    (TipoRegion.ENTRE, {"otra": "a", "desde": n(0), "hasta": n(1)}),
    (TipoRegion.ENCIMA, {"desde": n(0)}),
    (TipoRegion.ENCIMA, {"otra": "b"}),
])
def test_regiones_no_validas(tipo: TipoRegion, datos: dict[str, object]) -> None:
    with pytest.raises(ErrorFuncion):
        RegionFuncion(tipo, "a", Trama.DENSO, **datos)


def test_region_de_una_funcion_que_no_esta() -> None:
    with pytest.raises(ErrorFuncion, match="no está en la gráfica"):
        grafica("x", regiones=(RegionFuncion(TipoRegion.ENCIMA, "b", Trama.DENSO),))


# Ventana.
@pytest.mark.parametrize("expresiones, x, y", [
    (PARABOLA_Y_RECTA, 2, 4), (("x^2/100", "20"), 44.8, 20), (("sen(x)", "x/10"), 8.4, 0.84),
])
def test_ventana_con_todos_los_cortes(expresiones: tuple[str, ...], x: float, y: float) -> None:
    g = modelo(*expresiones)
    v = ventana_automatica(g, estudios(*expresiones), PAGINA)
    assert v.x_min < -x / 2 and v.x_max > x and v.y_min < 0 and v.y_max > y
    for e in estudios(*expresiones):
        comprobar_ventana(v, e, PAGINA)


def test_ventana_si_los_cortes_no_se_acaban() -> None:
    expresiones = ("sen(x)", "cos(x)")
    v = ventana_automatica(modelo(*expresiones), estudios(*expresiones), PAGINA)
    assert 2 * math.pi <= v.x_max <= 8 and v.x_min == -v.x_max


# Informe.
def region_de_prueba() -> RegionFuncion:
    return region_entre_cortes(
        hallar_cortes(modelo(*PARABOLA_Y_RECTA))[0], 0, Trama.HORIZONTAL, "Zona")


def test_informe_en_el_orden_previsto() -> None:
    g = grafica(*PARABOLA_Y_RECTA, regiones=(region_de_prueba(),))
    paginas = componer(
        estudios(*PARABOLA_Y_RECTA), g, OpcionesGrafica(), Tabla.ESPANOL,
        notacion=CON_PALABRAS)
    entero = " ".join(
        Traductor().a_texto(linea, Tabla.ESPANOL).strip()
        for p in paginas[:-1] for linea in p.lineas)
    posicion = 0
    for frase in (
        "Estudio de las funciones a y b", "Función a, línea continua", "a de x igual a",
        "Dominio", "Función b, línea discontinua", "b de x igual a", "Dominio",
        "Puntos de corte, de izquierda a derecha", "x igual a menos 1, y igual a 1.",
        "x igual a 2, y igual a 4.", "Líneas y claves", "Línea continua: función a.",
        "Línea discontinua: función b.", "Regiones", "Rayado horizontal: Zona, entre las curvas",
        "Puntos, de izquierda a derecha",
    ):
        posicion = entero.find(frase, posicion)
        assert posicion >= 0, frase
    assert np.array_equal(paginas[-1].malla.matriz, g.malla.matriz)


def test_cortes_de_izquierda_a_derecha_entre_todos_los_pares() -> None:
    seccion = redactar_cortes(
        hallar_cortes(modelo("x", "x^2-2", "3"), -5, 5), ES, Escritura.SIGNOS)
    assert [f.split(" se cortan en ")[0][-5:] for f in seccion.frases] == [
        "b y c", "a y b", "a y b", "b y c", "a y c"]
    assert "x = -1; y = -1." in seccion.frases[1]
    sin = redactar_cortes(hallar_cortes(modelo("x", "x+1"), -5, 5), CA)
    assert sin.frases == ("Les funcions a i b no es tallen en el rang de x dibuixat.",)


def test_leyenda_de_las_claves() -> None:
    def lineas(pagina: Pagina) -> list[str]:
        g = grafica("-x", "x", pagina=pagina)
        return dict(textos_grafica(g, OpcionesGrafica(), ES))["Líneas y claves"]

    assert lineas(PAGINA)[-1].startswith("La clave de cada función")
    # Sin letras, los rombos se distinguen por su orden.
    assert lineas(Pagina.desde_formato("A4"))[-1].endswith("De arriba abajo: b y a.")


# Prueba física.
@pytest.mark.parametrize("papel", ["A4", "A3"])
def test_cli_prueba_estilos(tmp_path: Path, papel: str) -> None:
    salida = tmp_path / "estilos.ibe"
    assert main(["prueba-estilos", "--papel", papel, "--salida", str(salida)]) == 0
    pagina = Pagina.desde_formato(papel, distancia_mm=2.5)
    malla = decodificar(salida.read_bytes()).a_malla(pagina)
    assert np.array_equal(malla.matriz, prueba_estilos(pagina).matriz)
