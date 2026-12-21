"""Lotes: errores por archivo, nombres repetidos, cancelación, informe, impresión y orden `lote`."""

import signal
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille import orden_lote
from imabraille.__main__ import main
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import Formato
from imabraille.nucleo import lotes
from imabraille.nucleo.cancelacion import Cancelado, comprobar_bandera
from imabraille.nucleo.filtros import PREAJUSTES, OpcionesFiltro
from imabraille.nucleo.informe_lote import Avance, InformeLote
from imabraille.nucleo.lotes import ErrorLote, Lote, OpcionesLote, buscar_archivos, ejecutar
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso

PAGINA = Pagina.desde_formato("A4")
OPCIONES = OpcionesLote(PAGINA, next(iter(PREAJUSTES)))


def _imagen(ruta: Path, fila: int = 60) -> Path:
    imagen = np.full((120, 160, 3), 255, np.uint8)
    imagen[fila:fila + 3, 20:140] = 0
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(ruta.suffix, imagen)[1].tofile(str(ruta))
    return ruta


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    """Tres imágenes y una dañada, que es la segunda."""
    entrada = tmp_path / "entrada ñ"
    for numero, nombre in enumerate(("a mapa.png", "c río.png", "d.png")):
        _imagen(entrada / nombre, 30 + 20 * numero)
    (entrada / "b dañada.png").write_bytes(b"esto no es una imagen")
    return entrada


def _ejecutar(
    archivos: tuple[Path, ...], salida: Path, opciones: OpcionesLote = OPCIONES
) -> tuple[InformeLote, list[Avance]]:
    avances: list[Avance] = []
    return ejecutar(Lote(archivos, opciones, salida), avances.append, lambda: False), avances


def test_un_archivo_danado_no_para_el_lote(carpeta: Path, tmp_path: Path) -> None:
    informe, avances = _ejecutar(buscar_archivos(carpeta), tmp_path / "salida")
    assert [bool(r.error) for r in informe.resultados] == [False, True, False, False]
    assert not informe.cancelado
    textos = [a.texto() for a in avances if a.resultado]
    assert textos[0] == "Archivo 1 de 4: a mapa.png, correcto"
    assert textos[1].startswith("Archivo 2 de 4: b dañada.png, error. «b dañada.png» no es")
    assert len(avances) == 8
    for resultado in informe.resultados:
        if not resultado.error:
            hojas = decodificar(resultado.salida.read_bytes()).a_paginas(PAGINA)
            assert hojas[0].malla.contar() == resultado.puntos > 0

    assert informe.ruta == tmp_path / "salida" / "informe_lote.txt"
    texto = informe.ruta.read_text(encoding="utf-8")
    assert "Correctos: 3. Con error: 1. Páginas: 3." in texto
    assert texto.count("Estado: correcto") == 3
    assert texto.count("Estado: error. ") == 1 and "no es una imagen reconocible" in texto
    assert texto.count("Tiempo: ") == 5
    assert f"Puntos en los gráficos: {informe.resultados[0].puntos}" in texto


def test_nombres_que_ya_existen(tmp_path: Path) -> None:
    archivos = (
        _imagen(tmp_path / "x" / "mapa.png"), _imagen(tmp_path / "y" / "mapa.png"),
        _imagen(tmp_path / "y" / "mapa.bmp"))
    salida = tmp_path / "salida"
    salida.mkdir()
    (salida / "mapa.ibe").write_bytes(b"anterior")
    informe, _ = _ejecutar(archivos, salida)
    assert [r.salida.name for r in informe.resultados] == [
        "mapa (2).ibe", "mapa (3).ibe", "mapa (4).ibe"]
    assert (salida / "mapa.ibe").read_bytes() == b"anterior"
    assert _ejecutar(archivos[:1], salida)[0].ruta.name == "informe_lote (2).txt"


def test_buscar_archivos(carpeta: Path) -> None:
    _imagen(carpeta / "sub" / "e.PNG")
    for nombre in ("informe_lote.txt", "Informe_lote (3).txt", "~$carta.docx", "datos.csv", "carta.txt"):
        (carpeta / nombre).write_text("Hola.", encoding="utf-8")
    nombres = [r.name for r in buscar_archivos(carpeta)]
    assert nombres == ["a mapa.png", "b dañada.png", "c río.png", "carta.txt", "d.png"]
    assert [r.name for r in buscar_archivos(carpeta, True)] == [*nombres, "e.PNG"]
    with pytest.raises(ErrorLote):
        buscar_archivos(carpeta / "no existe")


def test_documentos_e_impresion(carpeta: Path, tmp_path: Path) -> None:
    (carpeta / "carta.txt").write_text("Hola, mundo.", encoding="utf-8")
    (carpeta / "vacía.txt").write_text("", encoding="utf-8")
    archivos = tuple(carpeta / n for n in ("a mapa.png", "carta.txt", "d.png", "vacía.txt"))
    opciones = OpcionesLote(PAGINA, OPCIONES.preajuste, formato=Formato.BRF)
    informe, _ = _ejecutar(archivos, tmp_path / "salida", opciones)
    assert [r.salida and r.salida.name for r in informe.resultados] == [
        "a mapa.brf", "carta.brf", "d.brf", None]
    assert informe.errores[0].error.startswith("No tiene nada que convertir.")
    assert "3 archivos: 3 trabajos y unas 3 hojas" in informe.pregunta_imprimir()


def test_cancelar_entre_archivos(carpeta: Path, tmp_path: Path) -> None:
    avances: list[Avance] = []
    lote = Lote(buscar_archivos(carpeta), OPCIONES, tmp_path / "salida")
    informe = ejecutar(
        lote, avances.append, lambda: sum(a.resultado is not None for a in avances) == 2)
    assert informe.cancelado and len(informe.resultados) == 2
    assert [r.name for r in informe.pendientes] == ["c río.png", "d.png"]
    assert informe.resumen().startswith("Lote cancelado. Correctos: 1. Con error: 1. Sin convertir: 2.")
    assert informe.ruta.read_text(encoding="utf-8").count("Estado: sin convertir") == 2
    assert [r.name for r in (tmp_path / "salida").glob("*.ibe")] == ["a mapa.ibe"]


@pytest.mark.parametrize("nombre", PREAJUSTES)
def test_cancelar_dentro_de_la_deteccion(nombre: str) -> None:
    imagen = np.full((400, 400, 3), 255, np.uint8)
    for posicion in range(20, 400, 40):
        cv2.circle(imagen, (posicion, posicion), 12, (0, 0, 0), 2)
    consultas = 0

    def cancelado() -> bool:
        nonlocal consultas
        consultas += 1
        return consultas == 5

    proceso = Proceso(imagen, PAGINA, comprobar=comprobar_bandera(cancelado))
    with pytest.raises(Cancelado):
        proceso.detectar(PREAJUSTES[nombre].preproceso, PREAJUSTES[nombre].filtro.modo)
    # Se puede repetir: no queda a medias en la memoria.
    assert proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro()).malla.contar()


def test_un_error_no_previsto_no_para_el_lote(
    carpeta: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = lotes._imagen

    def fallar(origen: Path, *resto: object) -> object:
        if origen.name.startswith("a"):
            raise RuntimeError("fallo")
        return original(origen, *resto)

    monkeypatch.setattr(lotes, "_imagen", fallar)
    informe, _ = _ejecutar(buscar_archivos(carpeta), tmp_path / "salida")
    assert informe.resultados[0].error.startswith("Error inesperado")
    assert len(informe.errores) == 2


def test_ruta_larga(tmp_path: Path) -> None:
    larga = tmp_path / ("niño " * 10 + "x") / ("año " * 12 + "x") / ("ó" * 60) / ("ú" * 60)
    try:
        origen = _imagen_en_ruta_larga(larga)
    except OSError:
        pytest.skip("Este Windows no admite rutas de más de 260 caracteres.")
    assert len(str(origen)) > 260
    informe, _ = _ejecutar((origen,), larga / "salida")
    assert not informe.errores and informe.resultados[0].salida.exists()


def _imagen_en_ruta_larga(carpeta: Path) -> Path:
    carpeta.mkdir(parents=True)
    imagen = np.full((120, 160), 255, np.uint8)
    imagen[60:63, 20:140] = 0
    ruta = carpeta / "dibujo.png"
    ruta.write_bytes(cv2.imencode(".png", imagen)[1].tobytes())
    return ruta


def test_orden_lote(
    carpeta: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    salida = tmp_path / "salida"
    orden = ["lote", str(carpeta), "--preajuste", "mapa", "--formato", "bra", "--salida", str(salida)]
    assert main(orden) == 1
    texto = capsys.readouterr().out
    assert "Archivo 2 de 4: b dañada.png, error." in texto and "Informe guardado en" in texto
    assert len(list(salida.glob("*.bra"))) == 3

    (carpeta / "b dañada.png").unlink()
    assert main(orden) == 0

    # Ctrl+C tras el primer archivo.
    anterior = signal.getsignal(signal.SIGINT)
    monkeypatch.setattr(
        orden_lote, "_escribir_avance",
        lambda avance: avance.resultado and signal.raise_signal(signal.SIGINT))
    assert main(orden) == 2
    assert "Sin convertir: 2." in capsys.readouterr().out
    assert signal.getsignal(signal.SIGINT) is anterior

    assert main(["lote", str(tmp_path / "nada"), "--salida", str(salida)]) == 2
    (tmp_path / "vacía").mkdir()
    assert main(["lote", str(tmp_path / "vacía"), "--salida", str(salida)]) == 2
    assert main(["lote", str(carpeta), "--salida", str(carpeta / "d.png")]) == 2
