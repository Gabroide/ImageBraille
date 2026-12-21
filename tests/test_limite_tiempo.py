"""Operaciones en un proceso aparte, con límite de tiempo."""

import time

import pytest

from imabraille.nucleo.funciones.limite_tiempo import Ejecutor, OperacionFallida, TiempoAgotado


@pytest.fixture(scope="module")
def ejecutor() -> Ejecutor:
    ejecutor = Ejecutor("math")
    yield ejecutor
    ejecutor.cerrar()


def test_resultado_y_error(ejecutor: Ejecutor) -> None:
    assert ejecutor.ejecutar(pow, 2, 10) == 1024
    with pytest.raises(OperacionFallida, match="ZeroDivisionError"):
        ejecutor.ejecutar(divmod, 1, 0)
    assert ejecutor.ejecutar(pow, 3, 2) == 9


def test_se_corta_al_agotar_el_tiempo_y_sigue_funcionando(ejecutor: Ejecutor) -> None:
    ejecutor.ejecutar(pow, 2, 2)  # que el arranque no cuente en la medida
    inicio = time.perf_counter()
    with pytest.raises(TiempoAgotado):
        ejecutor.ejecutar(time.sleep, 30, limite=0.2)
    assert time.perf_counter() - inicio < 5
    assert ejecutor.ejecutar(pow, 2, 3) == 8


def test_tras_cerrar_arranca_otro_proceso(ejecutor: Ejecutor) -> None:
    ejecutor.cerrar()
    assert ejecutor.ejecutar(pow, 2, 4) == 16
