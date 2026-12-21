"""Flujo completo: imagen → .prn → decodificador, caché de detección y CLI."""

import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.__main__ import buscar_preajuste, main
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_trabajo
from imabraille.nucleo import proceso as modulo_proceso
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.preproceso import OpcionesPreproceso

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)


def dibujo() -> np.ndarray:
    imagen = np.full((300, 400, 3), 255, np.uint8)
    cv2.line(imagen, (40, 150), (360, 150), (0, 0, 0), 5)
    cv2.circle(imagen, (200, 150), 100, (0, 0, 0), 5)
    cv2.line(imagen, (10, 10), (14, 10), (0, 0, 0), 3)  # ruido de menos de 3 mm
    return imagen


def test_flujo_completo_hasta_el_decodificador() -> None:
    proceso = Proceso(dibujo(), PAGINA)
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert len(resultado.conservadas) < len(resultado.detectadas)
    assert resultado.malla.contar() > 100
    vuelta = decodificar(generar_trabajo(resultado.malla, PAGINA)).a_malla(PAGINA)
    assert np.array_equal(vuelta.matriz, resultado.malla.matriz)


def test_deteccion_en_memoria_y_borrados_al_cambiar_filtros(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llamadas = []
    original = modulo_proceso.detectar_lineas
    monkeypatch.setattr(
        modulo_proceso, "detectar_lineas", lambda *a: llamadas.append(1) or original(*a)
    )
    proceso = Proceso(dibujo(), PAGINA)
    antes = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    fila, columna = (int(v[0]) for v in np.nonzero(antes.malla.matriz))
    proceso.edicion.borrar(fila, columna)
    despues = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro(longitud_min_mm=0.0))
    assert len(llamadas) == 1
    assert len(despues.conservadas) > len(antes.conservadas)
    assert despues.conversion.malla.tiene(fila, columna)
    assert not despues.malla.tiene(fila, columna)


def test_buscar_preajuste() -> None:
    assert buscar_preajuste("FOTOGRAFIA") is PREAJUSTES["Fotografía"]
    assert buscar_preajuste("mapa") is PREAJUSTES["Mapa"]
    with pytest.raises(ValueError):
        buscar_preajuste("d")  # ambiguo: dibujo y diagrama


def test_cli_convertir(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    imagen, salida = tmp_path / "dibujo ñ.png", tmp_path / "salida" / "x.prn"
    cv2.imencode(".png", dibujo())[1].tofile(str(imagen))
    codigo = main(
        ["convertir", str(imagen), "--preajuste", "diagrama", "--papel", "A4",
         "--distancia", "2.0", "--salida", str(salida), "--vista"]
    )
    texto = capsys.readouterr().out
    assert codigo == 0
    assert "Diagrama o esquema" in texto and "⠀" in texto
    assert decodificar(salida.read_bytes()).a_malla(PAGINA).contar() > 100


def test_cli_convertir_errores(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    salida = str(tmp_path / "x.prn")
    assert main(["convertir", str(tmp_path / "no.png"), "--salida", salida]) == 2
    assert main(["convertir", "a.png", "--preajuste", "nada", "--salida", salida]) == 2
    assert "Error" in capsys.readouterr().err


def test_vista_con_la_salida_redirigida(tmp_path: Path) -> None:
    imagen = tmp_path / "dibujo.png"
    cv2.imencode(".png", dibujo())[1].tofile(str(imagen))
    resultado = subprocess.run(
        [sys.executable, "-m", "imabraille", "convertir", str(imagen),
         "--salida", str(tmp_path / "x.prn"), "--vista"],
        capture_output=True, env=os.environ | {"PYTHONIOENCODING": "cp1252"},
    )
    assert resultado.returncode == 0, resultado.stderr
    assert "⠀" in resultado.stdout.decode("utf-8")
