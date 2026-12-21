"""Lógica de la interfaz sin abrir ventanas: texto de las filas y agrupación de cambios."""

import threading
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from imabraille.gui import archivo
from imabraille.gui.panel_lineas import Orden, consejo_sin_lineas, filas_lista, texto_fila
from imabraille.gui.tarea import Tarea
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.linea import Color, Linea, Orientacion
from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral
from imabraille.nucleo.trazado import ModoDeteccion


def _linea(ident: str, longitud: float, color: Color = Color.NEGRO_GRIS) -> Linea:
    return Linea(ident, ((0, 0), (int(longitud), 0)), False, longitud, 3.0, 80.0, color,
                 Orientacion.HORIZONTAL, True)


def test_texto_fila_activada():
    texto = texto_fila(12, _linea("a", 45), 45.0, None, False)
    assert texto == "Línea 12, horizontal, 45 milímetros, negra o gris, activada"


def test_texto_fila_descartada_y_manual():
    linea = _linea("a", 2, Color.ROJO)
    assert texto_fila(3, linea, 2.5, "Más corta de 3 mm", False) == (
        "Línea 3, horizontal, 2,5 milímetros, roja, desactivada, más corta de 3 mm"
    )
    assert texto_fila(3, linea, 2.5, "Desactivada a mano", True).endswith("desactivada a mano")
    assert texto_fila(3, linea, 2.5, None, True).endswith("activada a mano")


def test_filas_numero_fijo_al_ordenar_y_motivo():
    lineas = [_linea("a", 10), _linea("b", 50), _linea("c", 1)]
    por_posicion = filas_lista(lineas, OpcionesFiltro(), 1.0, {}, Orden.POSICION)
    assert [f.numero for f in por_posicion] == [1, 2, 3]
    assert [f.activada for f in por_posicion] == [True, True, False]
    assert "más corta de 3 mm" in por_posicion[2].texto
    por_longitud = filas_lista(lineas, OpcionesFiltro(), 1.0, {"b": False}, Orden.LONGITUD)
    assert [f.numero for f in por_longitud] == [2, 1, 3]
    assert not por_longitud[0].activada
    assert por_longitud[0].texto.endswith("desactivada a mano")


def test_consejo_sin_lineas():
    pre, fil = OpcionesPreproceso(), OpcionesFiltro()
    assert consejo_sin_lineas(pre, fil, 5, 2) is None
    assert "longitud mínima (ahora 3 mm)" in consejo_sin_lineas(pre, fil, 5, 0)
    assert "umbral adaptativo" in consejo_sin_lineas(pre, fil, 0, 0)
    adaptativo = OpcionesPreproceso(umbral=Umbral.ADAPTATIVO)
    assert "Canny" in consejo_sin_lineas(adaptativo, fil, 0, 0)
    canny = OpcionesFiltro(modo=ModoDeteccion.BORDES_CANNY)
    assert "suavizado" in consejo_sin_lineas(adaptativo, canny, 0, 0)


class _Registro:
    def __init__(self, funcion) -> None:
        self.llamadas: list[tuple] = []
        self.resultados: list = []
        self.empiezos = 0
        self.hecho = threading.Event()

        def calcular(*argumentos):
            self.llamadas.append(argumentos)
            return funcion(*argumentos)

        def terminar(resultado):
            self.resultados.append(resultado)
            self.hecho.set()

        def empezar():
            self.empiezos += 1

        self.tarea = Tarea(calcular, empezar, terminar, lambda e: None,
                           lambda f, *a: f(*a), espera=0.05)


def test_cambios_seguidos_se_agrupan():
    registro = _Registro(lambda valor: valor * 2)
    for valor in range(5):
        registro.tarea.pedir(valor)
    assert registro.hecho.wait(2)
    time.sleep(0.15)
    assert registro.llamadas == [(4,)]
    assert registro.resultados == [8]
    assert registro.empiezos == 1


def test_resultado_antiguo_se_descarta():
    en_curso = threading.Event()
    seguir = threading.Event()

    def lenta(valor):
        if valor == 1:
            en_curso.set()
            seguir.wait(2)
        return valor

    registro = _Registro(lenta)
    registro.tarea.pedir(1)
    assert en_curso.wait(2)
    registro.tarea.pedir(2)
    seguir.set()
    assert registro.hecho.wait(2)
    time.sleep(0.15)
    assert registro.llamadas == [(1,), (2,)]
    assert registro.resultados == [2]


def test_cancelar_no_entrega_nada():
    registro = _Registro(lambda valor: valor)
    registro.tarea.pedir(1)
    registro.tarea.cancelar()
    time.sleep(0.2)
    assert registro.llamadas == [] and registro.resultados == []


def test_guardar_un_proyecto_nuevo_pide_la_ruta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ruta = tmp_path / "p.imabraille"
    ventana = Mock()
    ventana.documento.abierto, ventana.documento.editando = False, None
    guardar = Mock()
    monkeypatch.setattr(archivo, "elegir_ruta", lambda *_: ruta)
    monkeypatch.setattr(archivo, "guardar_proyecto", guardar)
    monkeypatch.setattr(archivo.Archivo, "_estado", lambda _self: None)
    assert archivo.Archivo(ventana).guardar()
    assert guardar.call_args.args[1] == ruta
