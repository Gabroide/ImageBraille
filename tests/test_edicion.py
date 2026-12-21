"""Capa de edición manual: operaciones, deshacer y rehacer."""

from imabraille.nucleo.edicion import PASOS_DESHACER, CapaEdicion
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)


def malla_con(puntos: list[tuple[int, int]]) -> MallaPuntos:
    malla = MallaPuntos(PAGINA)
    for fila, columna in puntos:
        malla.poner(fila, columna)
    return malla


def activos(malla: MallaPuntos) -> set[tuple[int, int]]:
    return {(f, c) for f in range(malla.filas) for c in range(malla.columnas) if malla.tiene(f, c)}


TRAZO = [(5, c) for c in range(5, 15)]
SUELTOS = [(20, 20), (30, 3)]


def test_borrar_y_poner() -> None:
    capa = CapaEdicion()
    capa.borrar(5, 5)
    capa.poner(40, 40)
    resultado = activos(capa.aplicar(malla_con(TRAZO)))
    assert (5, 5) not in resultado and (40, 40) in resultado
    capa.poner(5, 5)
    assert (5, 5) in activos(capa.aplicar(malla_con(TRAZO)))
    assert (5, 5) not in capa.borrados


def test_borrados_siguen_al_cambiar_la_malla() -> None:
    capa = CapaEdicion()
    capa.borrar(5, 7)
    otra = malla_con(TRAZO + [(6, 7), (7, 7)])  # como si cambiaran los filtros
    resultado = activos(capa.aplicar(otra))
    assert (5, 7) not in resultado and (6, 7) in resultado


def test_rectangulo_grupo_y_aislados() -> None:
    generada = malla_con(TRAZO + SUELTOS)
    capa = CapaEdicion()
    capa.borrar_rectangulo(generada, 6, 12, 4, 8)  # esquinas en cualquier orden
    assert activos(capa.aplicar(generada)) == set(TRAZO[:3] + TRAZO[8:] + SUELTOS)
    capa.borrar_grupo(generada, 5, 13)
    assert activos(capa.aplicar(generada)) == set(TRAZO[:3] + SUELTOS)
    capa.borrar_aislados(generada)
    assert activos(capa.aplicar(generada)) == set(TRAZO[:3])
    capa.borrar_grupo(generada, 50, 50)  # punto vacío: no hace nada
    assert capa.puede_deshacer


def test_cada_operacion_es_un_paso() -> None:
    generada = malla_con(TRAZO + SUELTOS)
    capa = CapaEdicion()
    capa.borrar_grupo(generada, 5, 5)
    capa.borrar_aislados(generada)
    assert activos(capa.aplicar(generada)) == set()
    capa.deshacer()
    assert activos(capa.aplicar(generada)) == set(SUELTOS)
    capa.deshacer()
    assert activos(capa.aplicar(generada)) == set(TRAZO + SUELTOS)
    assert not capa.puede_deshacer
    capa.rehacer()
    capa.rehacer()
    assert activos(capa.aplicar(generada)) == set()
    assert not capa.puede_rehacer


def test_restablecer_se_deshace_y_una_operacion_borra_el_rehacer() -> None:
    capa = CapaEdicion()
    capa.borrar(1, 1)
    capa.poner(2, 2)
    capa.restablecer()
    assert not capa.borrados and not capa.anadidos
    capa.deshacer()
    assert capa.borrados == {(1, 1)} and capa.anadidos == {(2, 2)}
    capa.deshacer()
    capa.poner(3, 3)
    assert not capa.puede_rehacer


def test_limite_de_deshacer() -> None:
    capa = CapaEdicion()
    for columna in range(PASOS_DESHACER + 20):
        capa.poner(0, columna)
    pasos = 0
    while capa.puede_deshacer:
        capa.deshacer()
        pasos += 1
    assert pasos == PASOS_DESHACER
    assert len(capa.anadidos) == 20
