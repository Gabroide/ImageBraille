"""Gráfica táctil: ejes, cortes de la curva, símbolos, asíntotas y separación."""

from pathlib import Path

import cv2
import numpy as np
import pytest
from sympy import Expr, Integer, oo

from imabraille.__main__ import main
from imabraille.impresion.decodificador import decodificar
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar
from imabraille.nucleo.funciones.grafica import GraficaTactil, OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Limite, Tramo
from imabraille.nucleo.funciones.muestreo import polilineas
from imabraille.nucleo.funciones.puntos import ClasePunto
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, Simbolo
from imabraille.nucleo.funciones.ventana import Escala, crear_ventana
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")
SIMBOLOS = JuegoSimbolos()
CUADRADA = (-5.0, 5.0, -5.0, 5.0)  # el origen cae en la fila 68 y la columna 46


def tramo(
    texto: str, a: Expr = -oo, b: Expr = oo, con_a: bool = False, con_b: bool = False
) -> Tramo:
    a, b = (v if v in (oo, -oo) else Integer(v) for v in (a, b))
    return Tramo(interpretar(texto), Limite(a, con_a), Limite(b, con_b))


def grafica(
    *tramos: str | Tramo, rango: tuple[float, float, float, float] = CUADRADA, **opciones: object
) -> GraficaTactil:
    funcion = Funcion(tuple(t if isinstance(t, Tramo) else tramo(t) for t in tramos))
    ventana = crear_ventana(*rango, PAGINA)
    return dibujar(
        Grafica.de(funcion), (estudiar(funcion),), ventana, OpcionesGrafica(**opciones), PAGINA)


def ramas(texto: str, rango: tuple[float, float, float, float] = CUADRADA) -> list[np.ndarray]:
    funcion = Funcion((tramo(texto),))
    escala = Escala(crear_ventana(*rango, PAGINA), PAGINA)
    return polilineas(funcion, estudiar(funcion), escala)


def entorno(g: GraficaTactil, x: float, y: float, radio: int) -> np.ndarray:
    fila, columna = g.escala.a_punto(x, y, g.malla)
    return g.malla.matriz[
        fila - radio:fila + radio + 1, columna - radio:columna + radio + 1
    ]


def tiene(g: GraficaTactil, simbolo: Simbolo, x: float, y: float) -> bool:
    """Si en el punto está el símbolo con su margen vacío."""
    esperado = np.pad(simbolo.matriz, simbolo.margen)
    return np.array_equal(entorno(g, x, y, simbolo.radio + simbolo.margen), esperado)


def test_ejes_marcas_y_flechas() -> None:
    g = grafica(tramo("4", 3, 4))
    m = g.malla.matriz
    assert m[68, 4:].all() and not m[68, :4].any()
    assert m[:132, 46].all() and not m[132:, 46].any()
    # Flechas en el sentido positivo.
    assert m[66, 91] and m[67, 92] and m[69, 92] and m[70, 91]
    assert m[1, 45] and m[1, 47] and m[2, 44] and m[2, 48]
    for k in range(-5, 6):
        if k:
            columna = g.escala.a_punto(k, 0, g.malla)[1]
            assert m[67, columna] and m[69, columna]
            assert m[66, columna] == m[70, columna] == (k % 5 == 0)
    assert not m[67, 45] and not m[69, 47]


def test_ejes_en_el_borde() -> None:
    g = grafica("x", rango=(2, 10, 1, 12))
    assert g.malla.matriz[131, 4:].all() and g.malla.matriz[:132, 4].all()
    assert any("el eje x se dibuja en el borde, en y = 1." in a for a in g.avisos)
    assert any("el eje y se dibuja en el borde, en x = 2." in a for a in g.avisos)


def test_hiperbola_en_dos_ramas_sin_cruzar_la_asintota() -> None:
    izquierda, derecha = ramas("1/(x - 1)")
    asintota = Escala(crear_ventana(*CUADRADA, PAGINA), PAGINA).a_mm(
        np.array([1.0]), np.array([0.0])
    )[0, 0]
    assert izquierda[:, 0].max() < asintota < derecha[:, 0].min()
    assert izquierda[-1, 1] == pytest.approx(131 * 2)  # sale por abajo, en el borde
    assert derecha[0, 1] == pytest.approx(5 * 2)
    assert len(ramas("1/x")) == 2
    assert len(ramas("tan(x)")) == 5
    assert len(ramas("x^3")) == 1


def test_corte_aunque_el_estudio_no_conozca_la_asintota() -> None:
    funcion = Funcion((tramo("1/(x - 1)"),))
    escala = Escala(crear_ventana(*CUADRADA, PAGINA), PAGINA)
    assert len(polilineas(funcion, estudiar(Funcion((tramo("x"),))), escala)) == 2


def test_curva_muy_empinada_no_se_corta() -> None:
    (curva,) = ramas("1000x^3")
    assert np.abs(np.diff(curva[:, 1])).max() <= 2.0 + 1e-6


def test_punto_excluido() -> None:
    g = grafica("(x^2 - 1)/(x - 1)")
    assert tiene(g, SIMBOLOS.excluido, 1, 2)
    assert entorno(g, 1, 2, 3).sum() > SIMBOLOS.excluido.matriz.sum()  # la curva llega al anillo
    assert [p.clases for p in g.puntos] == [(ClasePunto.RAIZ,), (ClasePunto.EXCLUIDO,)]


def test_salto_con_los_dos_extremos() -> None:
    g = grafica(tramo("x - 2", b=2), tramo("x + 1", 2, 4, True, True))
    assert tiene(g, SIMBOLOS.excluido, 2, 0) and tiene(g, SIMBOLOS.incluido, 2, 3)
    assert tiene(g, SIMBOLOS.incluido, 4, 5)
    assert all(p.dibujado for p in g.puntos)
    x2 = g.escala.a_punto(2, 1.5, g.malla)[1]
    assert not g.malla.matriz[40:55, x2].any()


def test_salto_demasiado_pequeno_se_avisa() -> None:
    g = grafica(tramo("3", b=2), tramo("3.2", 2, con_a=True))
    assert [p.dibujado for p in g.puntos].count(False) == 1
    assert any("sin símbolo" in a for a in g.avisos)


def test_puntos_notables_de_izquierda_a_derecha() -> None:
    g = grafica("x^3 - 3x")
    assert [round(p.x.aproximado, 2) for p in g.puntos] == [-1.73, -1, 0, 1, 1.73]
    assert g.puntos[2].clases == (ClasePunto.RAIZ, ClasePunto.INFLEXION)
    assert all(tiene(g, SIMBOLOS.notable, p.x.aproximado, p.y.aproximado) for p in g.puntos)
    sin = grafica("x^3 - 3x", puntos_notables=False)
    assert sin.puntos == () and sin.malla.matriz[68, 4:].all()


def test_puntos_repetidos_en_cada_periodo() -> None:
    g = grafica("raiz(sen(x))", rango=(-7, 7, -5, 5))
    incluidos = [p.x.aproximado for p in g.puntos if ClasePunto.INCLUIDO in p.clases]
    assert incluidos == pytest.approx([k * np.pi for k in (-2, -1, 0, 1, 2)])
    media = grafica(tramo("sen(x)", a=0), rango=(-7, 7, -5, 5))
    assert [p.x.aproximado for p in media.puntos if ClasePunto.EXCLUIDO in p.clases] == [0]


def test_asintota_espaciada_y_opcional() -> None:
    con, sin = grafica("1/(x - 1)"), grafica("1/(x - 1)", asintotas=False)
    columna = con.escala.a_punto(1, 0, con.malla)[1]
    solo = np.argwhere(con.malla.matriz & ~sin.malla.matriz)
    assert set(solo[:, 1]) == {columna} and len(solo) > 10
    assert (np.diff(solo[:, 0]) % 4 == 0).all()
    # Deja al menos un punto vacío hasta la curva y los ejes.
    ocupado = cv2.dilate(sin.malla.matriz.astype(np.uint8), np.ones((3, 3), np.uint8))
    assert not ocupado[solo[:, 0], solo[:, 1]].any()
    assert any("y = 0 coincide con el eje x" in a for a in con.avisos)


def test_asintotas_de_un_solo_lado() -> None:
    con = grafica("raiz(x^2 + 1) - 2").malla.matriz
    sin = grafica("raiz(x^2 + 1) - 2", asintotas=False).malla.matriz
    solo = np.argwhere(con & ~sin)
    assert len(solo) and (solo[:, 0] < 68 + 26).all()  # forman una V, no un aspa


def test_separacion_avisada() -> None:
    assert any("La curva y el eje x quedan" in a for a in grafica("1/x", rango=(-5, 5, -10, 10)).avisos)
    assert any("La curva y el eje x quedan" in a for a in grafica("0.1").avisos)
    assert any("La curva y el eje x quedan" in a for a in grafica("0").avisos)
    assert grafica("x/2 + 1").avisos == ()


def test_curva_demasiado_apretada() -> None:
    g = grafica("sen(50x)", rango=(-0.6, 0.6, -2, 2))
    assert not any("tan deprisa" in a for a in g.avisos)
    g = grafica("sen(x^2)", rango=(-40, 40, -2, 2))
    assert any("tan deprisa" in a for a in g.avisos)


def test_cuadricula_sin_tocar_nada() -> None:
    sin, con = grafica("x^2", rango=(-9, 9, -9, 9)), grafica(
        "x^2", rango=(-9, 9, -9, 9), cuadricula=True
    )
    nuevos = np.argwhere(con.malla.matriz & ~sin.malla.matriz)
    assert len(nuevos) == 4
    for fila, columna in nuevos:
        assert con.malla.matriz[fila - 1:fila + 2, columna - 1:columna + 2].sum() == 1


def test_fuera_de_la_ventana() -> None:
    g = grafica("x^2 + 100")
    assert any("No hay curva" in a for a in g.avisos)
    assert any("por encima o por debajo" in a for a in g.avisos)


def test_misma_escala() -> None:
    escala = grafica("x", misma_escala=True).escala
    assert escala.mm_por_unidad_x == pytest.approx(escala.mm_por_unidad_y)


@pytest.mark.parametrize("dibujo", [("XX", "XX"), ("XXX", "X"), ("abc", "XXX", "XXX")])
def test_simbolo_no_valido(dibujo: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        Simbolo(dibujo, 1)


@pytest.mark.parametrize("papel", ["A4", "A3"])
def test_cli_prueba_simbolos(tmp_path: Path, papel: str) -> None:
    salida = tmp_path / "simbolos.ibe"
    assert main(["prueba-simbolos", "--papel", papel, "--salida", str(salida)]) == 0
    malla = decodificar(salida.read_bytes()).a_malla(Pagina.desde_formato(papel))
    assert np.array_equal(malla.matriz[5:8, 5:8], SIMBOLOS.incluido.matriz)
    assert np.array_equal(malla.matriz[16:21, 4:9], SIMBOLOS.excluido.matriz)
    assert np.array_equal(malla.matriz[29:32, 5:8], SIMBOLOS.notable.matriz)
