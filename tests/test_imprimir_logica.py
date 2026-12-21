"""Lógica del diálogo de imprimir sin abrir ventanas: resumen, avisos y canales."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.gui.dialogo_imprimir import crear_canal
from imabraille.gui.resumen_impresion import avisos_resultado, texto_papel, texto_resumen
from imabraille.impresion.canales import CanalArchivo, CanalColaWindows, CanalTCP, ErrorEnvio
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.configuracion import OpcionesImpresion, TipoCanal
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso


def test_resumen_con_avisos() -> None:
    pagina = Pagina.desde_formato("A4", horizontal=True, distancia_mm=2.5)
    imagen = np.full((200, 300, 3), 255, np.uint8)
    separacion = round(2 * 2.5 / Proceso(imagen, pagina).encaje.mm_por_px)
    cv2.line(imagen, (30, 100), (270, 100), (0, 0, 0), 1)
    cv2.line(imagen, (30, 100 + separacion), (270, 100 + separacion), (0, 0, 0), 1)
    resultado = Proceso(imagen, pagina).ejecutar(
        OpcionesPreproceso(suavizado_px=0), OpcionesFiltro())
    avisos = avisos_resultado(resultado)
    reparto = repartir([[PaginaGrafica(resultado.malla)]], False)
    assert len(avisos) == 1 and avisos[0].startswith("Líneas 1 y 2 demasiado juntas")
    texto = texto_resumen(reparto, pagina, avisos)
    assert "Papel: A4 horizontal, 297 por 210 mm." in texto
    assert "Distancia entre puntos: 2,5 mm." in texto
    assert f"Puntos: {resultado.malla.contar()}." in texto
    assert texto.endswith(avisos[0])
    assert "Avisos: ninguno." in texto_resumen(reparto, pagina, [])


def test_resumen_de_texto() -> None:
    pagina = Pagina.desde_formato("A4")
    texto = texto_resumen(repartir([[PaginaTexto(((1,),))] * 2], True), pagina, [])
    assert "Páginas: 2." in texto
    assert "Hojas: 1. Caras impresas: 2. Páginas en blanco añadidas: 0." in texto
    assert f"hasta {pagina.caracteres_por_linea} caracteres por línea" in texto
    assert "Puntos" not in texto and "Avisos" not in texto and "Trabajos" not in texto


def test_papel_vertical() -> None:
    assert texto_papel(Pagina.desde_formato("A3")) == "A3 vertical, 297 por 420 mm"


def test_crear_canal(tmp_path: Path) -> None:
    canal, destino = crear_canal(OpcionesImpresion(TipoCanal.COLA, cola="Index"), "")
    assert isinstance(canal, CanalColaWindows) and "Index" in destino
    canal, destino = crear_canal(OpcionesImpresion(TipoCanal.RED, equipo="h", puerto=9101), "")
    assert isinstance(canal, CanalTCP) and destino == "h:9101"
    canal, _ = crear_canal(OpcionesImpresion(TipoCanal.ARCHIVO), str(tmp_path / "v1.2"))
    assert isinstance(canal, CanalArchivo) and canal.ruta == tmp_path / "v1.2.prn"


@pytest.mark.parametrize("tipo", list(TipoCanal))
def test_crear_canal_sin_datos(tipo: TipoCanal) -> None:
    with pytest.raises(ErrorEnvio):
        crear_canal(OpcionesImpresion(tipo), "")


def test_crear_canal_exige_ruta_completa() -> None:
    with pytest.raises(ErrorEnvio, match="completa"):
        crear_canal(OpcionesImpresion(TipoCanal.ARCHIVO), "suelto.prn")
