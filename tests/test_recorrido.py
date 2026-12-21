"""Recorrido de la gráfica: pasos, saltos, eventos, cambio de función, textos y paso elegido."""

from functools import cache

import pytest

from imabraille.i18n import CASTELLANO, Contenido, contenido
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.lugares import ClaseEvento
from imabraille.nucleo.funciones.modelo import Funcion, Grafica
from imabraille.nucleo.funciones.recorrido import Anuncio, RecorridoGrafica, TipoPaso
from imabraille.nucleo.funciones.resultados import Estudio
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.ventana import crear_ventana
from imabraille.nucleo.pagina import Pagina
from imabraille.orden_grafica import leer_tramo

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
RANGO = (-5.0, 5.0, -5.0, 5.0)


def modelo(*expresiones: str) -> Grafica:
    """Los tramos de cada función, separados por una barra."""
    return Grafica.de(*(
        Funcion(tuple(leer_tramo(t) for t in e.split("|"))) for e in expresiones))


@cache
def estudios(*expresiones: str) -> tuple[Estudio, ...]:
    return tuple(estudiar(c.funcion) for c in modelo(*expresiones).curvas)


def recorrido(
    *expresiones: str, rango: tuple[float, ...] = RANGO,
    escritura: Escritura = Escritura.SIGNOS, idioma: Contenido = CASTELLANO,
) -> RecorridoGrafica:
    datos = estudios(*expresiones)
    grafica = dibujar(
        modelo(*expresiones), datos, crear_ventana(*rango, PAGINA, paso_x=1.0),
        OpcionesGrafica(), PAGINA)
    return RecorridoGrafica(grafica, datos, idioma, escritura)


def hasta_el_final(r: RecorridoGrafica) -> dict[float, Anuncio]:
    """Anuncio de cada paso, por su x."""
    anuncios = {}
    while r.x < r._ventana.x_max:
        anuncio = r.avanzar()
        anuncios[r.x] = anuncio
    return anuncios


def con_eventos(anuncios: dict[float, Anuncio]) -> dict[float, list[ClaseEvento]]:
    return {x: [e.clase for e in a.eventos] for x, a in anuncios.items() if a.eventos}


# Pasos.
def test_parabola_de_izquierda_a_derecha() -> None:
    r = recorrido("x^2-4", rango=(-3.0, 3.0, -5.0, 5.0))
    assert r.anunciar().texto == "x -3; y 5; decreciente."
    anuncios = hasta_el_final(r)
    assert len(anuncios) == 60
    assert con_eventos(anuncios) == {x: [ClaseEvento.NOTABLE] for x in (-2.0, 0.0, 2.0)}
    assert anuncios[-2.0].texto == "Corte con el eje x, x -2; y 0; decreciente."
    assert anuncios[0.0].texto == "Mínimo relativo, x 0; y -4."
    assert anuncios[2.0].texto == "Corte con el eje x, x 2; y 0; creciente."
    assert anuncios[0.3].texto == "x 0,3; y -3,91; creciente."


def test_bordes_de_la_ventana() -> None:
    r = recorrido("x^2-4", rango=(-2.95, 2.95, -5.0, 5.0))
    assert r.retroceder().texto.startswith("Principio de la ventana. x -2,95;")
    r.avanzar()
    assert r.x == -2.9
    assert r.ir_al_final().texto.startswith("Final de la ventana. x 2,95;")
    assert r.avanzar().texto.startswith("Final de la ventana. x 2,95;")
    r.retroceder()
    assert r.x == 2.9
    r.ir_al_inicio()
    assert r.x == -2.95


def test_punto_notable_entre_dos_pasos() -> None:
    r = recorrido("x^2-2")
    r.poner_paso(TipoPaso.MARCA)
    while r.x < 1:
        r.avanzar()
    ida = r.avanzar()
    assert ida.texto == (
        "Corte con el eje x, x 1,414; y 0. x 2; y 2; creciente.")
    assert [e.clase for e in ida.eventos] == [ClaseEvento.NOTABLE]
    vuelta = r.retroceder()
    assert vuelta.texto == (
        "Corte con el eje x, x 1,414; y 0. x 1; y -1; creciente.")


def test_varios_eventos_en_el_orden_del_movimiento() -> None:
    r = recorrido("x^2-2")
    r.poner_paso(TipoPaso.OTRO, "4")
    r.ir_al_final()
    r.retroceder()
    assert r.x == 4
    xs = [e.x for e in r.retroceder().eventos]
    assert xs == pytest.approx([2**0.5, 0.0])


# Saltos.
def test_saltos_entre_puntos_notables() -> None:
    r = recorrido("x^3-3x")
    hallados = []
    while not (anuncio := r.siguiente_notable()).texto.startswith("No hay más"):
        hallados.append((round(r.x, 3), anuncio.texto.split(", x")[0]))
    assert hallados == [
        (-1.732, "Corte con el eje x"), (-1.0, "Máximo relativo"),
        (0.0, "Corte con el eje x. Punto de inflexión"), (1.0, "Mínimo relativo"),
        (1.732, "Corte con el eje x"),
    ]
    assert r.anterior_notable().texto == "Mínimo relativo, x 1; y -2."
    r.ir_al_inicio()
    assert r.anterior_notable().texto.startswith("No hay más puntos notables a la izquierda. x -5;")


# Discontinuidades, dominio y tramos.
def test_hiperbola() -> None:
    anuncios = hasta_el_final(recorrido("1/x"))
    assert con_eventos(anuncios) == {
        0.0: [ClaseEvento.DISCONTINUIDAD, ClaseEvento.FUERA_DEL_DOMINIO]}
    assert anuncios[0.0].texto == (
        "Discontinuidad infinita: por la izquierda, f(x) → -∞; por la derecha, f(x) → +∞. "
        "x 0; fuera del dominio.")
    assert anuncios[0.1].texto == "x 0,1; y 10; fuera de la ventana; decreciente."


def test_tangente_no_da_valor_en_sus_asintotas() -> None:
    r = recorrido("tan(x)")
    asintotas = []
    for _ in range(20):
        anuncio = r.siguiente_notable()
        if any(e.clase is ClaseEvento.DISCONTINUIDAD for e in anuncio.eventos):
            asintotas.append(r.x)
            assert "fuera del dominio" in anuncio.texto
    assert sorted(set(asintotas)) == pytest.approx([-4.712389, -1.570796, 1.570796, 4.712389])


def test_fuera_del_dominio() -> None:
    r = recorrido("raiz(x)")
    anuncios = hasta_el_final(r)
    assert anuncios[-1.0].texto == "x -1; fuera del dominio."
    assert [e.clase for e in anuncios[-1.0].eventos] == [ClaseEvento.FUERA_DEL_DOMINIO]
    assert anuncios[0.0].texto == (
        "Extremo del dominio, punto incluido. Corte con el eje x. x 0; y 0.")
    logaritmo = hasta_el_final(recorrido("ln(x)"))
    assert logaritmo[0.0].texto == (
        "Extremo del dominio, punto no incluido: por la derecha, f(x) → -∞. "
        "x 0; fuera del dominio.")


@pytest.mark.parametrize(("expresion", "incluido", "valor"), [
    ("x si x<1|3 si x>=1", "punto incluido en el tramo de la derecha", "y 3"),
    ("x si x<=1|3 si x>1", "punto incluido en el tramo de la izquierda", "y 1"),
    ("x si x<1|3 si x>1", "punto no incluido en ninguno de los dos", "fuera del dominio"),
])
def test_union_de_tramos(expresion: str, incluido: str, valor: str) -> None:
    anuncio = hasta_el_final(recorrido(expresion))[1.0]
    clases = [e.clase for e in anuncio.eventos]
    assert clases[:2] == [ClaseEvento.UNION, ClaseEvento.DISCONTINUIDAD]
    assert anuncio.texto.startswith(
        f"Unión de tramos, {incluido}. Discontinuidad de salto finito: "
        "por la izquierda, f(x) → 1; por la derecha, f(x) → 3")
    assert anuncio.texto.endswith(f"x 1; {valor}.")


def test_union_continua() -> None:
    anuncio = hasta_el_final(recorrido("x si x<1|2x-1 si x>=1"))[1.0]
    assert anuncio.texto == (
        "Unión de tramos, punto incluido en el tramo de la derecha. x 1; y 1; creciente.")


def test_funcion_periodica_fuera_del_periodo_estudiado() -> None:
    r = recorrido("sen(x)", rango=(-9.5, 9.5, -5.0, 5.0))
    anuncios = hasta_el_final(r)
    for x, tendencia in ((-9.0, "decreciente"), (-7.0, "creciente"), (0.0, "creciente"),
                         (4.0, "decreciente"), (7.0, "creciente")):
        assert anuncios[x].texto.endswith(f"; {tendencia}.")


# Varias funciones.
def test_cambiar_de_funcion_conserva_x() -> None:
    r = recorrido("x^2", "x+2")
    while r.x < 1:
        r.avanzar()
    assert r.cambiar_funcion(1).texto == "Función b, línea discontinua. x 1; y 3; creciente."
    assert (r.activa, r.x) == (1, 1.0)
    assert r.cambiar_funcion(1).texto == "Función a, línea continua. x 1; y 1; creciente."
    r.cambiar_funcion(-1)
    assert r.activa == 1
    r.siguiente_notable()
    assert r.anunciar().texto == "Corte entre funciones, x 2; y 4; creciente."


def test_una_sola_funcion() -> None:
    assert recorrido("x").cambiar_funcion(1).texto.startswith("Solo hay una función. x -5;")


# Paso.
def test_paso_elegido() -> None:
    r = recorrido("x")
    assert r.poner_paso(TipoPaso.OTRO, "0,25") == "Paso: 0,25."
    r.avanzar()
    assert r.x == -4.75
    assert r.poner_paso(TipoPaso.MARCA) == "Paso: 1."
    r.avanzar()
    assert r.x == -4
    assert r.poner_paso(TipoPaso.DECIMA) == "Paso: 0,1."
    for escrito in ("", "x", "hola", "0", "-1", "11", "0,0001", "1/0"):
        with pytest.raises(ValueError):
            r.poner_paso(TipoPaso.OTRO, escrito)
    assert r.paso == pytest.approx(0.1)


def test_paso_corto_con_mas_decimales() -> None:
    r = recorrido("x")
    r.poner_paso(TipoPaso.OTRO, "0,0025")
    assert r.avanzar().texto.startswith("x -4,9975; y -4,9975;")


# Textos y cursor.
def test_textos_con_palabras_y_en_catalan() -> None:
    r = recorrido("1/x", escritura=Escritura.PALABRAS)
    assert r.anunciar().texto == "x menos 5; y menos 0,2; decreciente."
    assert "tiende a menos infinito" in r.siguiente_notable().texto
    r = recorrido("x si x<1|3 si x>=1", escritura=Escritura.PALABRAS, idioma=contenido("ca"))
    assert r.anunciar().texto == "x menys 5; y menys 5; creixent."
    assert "Tall amb l'eix x, x 0; y 0" in r.siguiente_notable().texto
    assert "Unió de trams, punt inclòs en el tram de la dreta" in r.siguiente_notable().texto


def test_resumen() -> None:
    resumen = recorrido("x^2-4").resumen()
    for parte in ("x² - 4", "Dominio", "Corta el eje x en x = -2", "Mínimo relativo", "asíntotas"):
        assert parte in resumen
    assert "Concavidad" not in resumen


def test_punto_del_cursor() -> None:
    r = recorrido("1/x")
    assert r.punto == (-5.0, pytest.approx(-0.2))
    r.siguiente_notable()
    assert r.punto == (0.0, 0.0)  # sin valor: sobre el eje x
    r.avanzar()
    assert r.punto == (0.1, 5.0)  # fuera de la ventana: en su borde
