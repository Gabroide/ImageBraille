"""Apariencia: validación, contraste de los temas, configuración e imagen de fondo."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.apariencia import (
    COLORES,
    PALETAS,
    Apariencia,
    EstiloFoco,
    Paleta,
    Tema,
    avisos_contraste,
    contraste,
    imagen_de_fondo,
)
from imabraille.nucleo.configuracion import (
    Configuracion,
    OpcionesImpresion,
    cargar_configuracion,
    guardar_configuracion,
)

SISTEMA = Paleta("#FFFFFF", "#000000", "#000000", "#000000", "#000000", "#000000", "#0078D7")


@pytest.mark.parametrize("malo", [
    {"letra_pct": 99}, {"letra_pct": 110}, {"letra_pct": 325}, {"tipo_letra": "Comic Sans MS"},
    {"foco_grosor": 1}, {"foco_grosor": 9}, {"punto_pct": 25}, {"punto_pct": 175},
    {"imagen_opacidad": -1}, {"imagen_opacidad": 101}, {"foco_color": "amarillo"},
    {"puntos_color": "#FFF"}, {"cursor_color": ""},
])
def test_valores_no_validos(malo: dict) -> None:
    with pytest.raises(ValueError):
        Apariencia(**malo)


def test_limites_validos() -> None:
    Apariencia(letra_pct=100, foco_grosor=2, punto_pct=50, imagen_opacidad=0)
    Apariencia(letra_pct=300, foco_grosor=8, punto_pct=150, imagen_opacidad=100)
    for color in COLORES.values():
        Apariencia(foco_color=color)


def test_pasos_de_letra() -> None:
    assert Apariencia().con_letra(1).letra_pct == 125
    assert Apariencia().con_letra(-1).letra_pct == 100
    assert Apariencia(letra_pct=300).con_letra(1).letra_pct == 300


def test_contraste_wcag() -> None:
    assert contraste("#000000", "#FFFFFF") == pytest.approx(21)
    assert contraste("#FFFFFF", "#FFFFFF") == pytest.approx(1)
    assert contraste("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


def test_contraste_de_cada_tema() -> None:
    assert set(PALETAS) == set(Tema) - {Tema.SISTEMA}
    for paleta in PALETAS.values():
        assert contraste(paleta.texto, paleta.fondo) >= 4.5
        for color in (paleta.foco, paleta.puntos, paleta.cursor, paleta.seleccion, paleta.resaltado):
            assert contraste(color, paleta.fondo) >= 3
        assert avisos_contraste(paleta) == []


def test_aviso_de_contraste_bajo() -> None:
    paleta = Apariencia(tema=Tema.CLARO, puntos_color="#FFFF00").paleta(SISTEMA, False)
    assert avisos_contraste(paleta) == [
        "Contraste de los puntos insuficiente: 1,0 a 1. El mínimo es 3 a 1."]
    assert avisos_contraste(replace(PALETAS[Tema.CLARO], texto="#808080")) == [
        "Contraste del texto insuficiente: 3,9 a 1. El mínimo es 4,5 a 1."]


def test_paleta_con_colores_propios_y_contraste_alto() -> None:
    apariencia = Apariencia(tema=Tema.OSCURO, foco_color="#FF0000")
    assert apariencia.paleta(SISTEMA, False) == replace(PALETAS[Tema.OSCURO], foco="#FF0000")
    assert apariencia.paleta(SISTEMA, True) == SISTEMA
    assert Apariencia().paleta(SISTEMA, False) == SISTEMA


def test_guardar_y_cargar(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    apariencia = Apariencia(
        Tema.AMARILLO_NEGRO, 250, "Verdana", 8, EstiloFoco.DISCONTINUO, "#FF0000", 150,
        "#00FFFF", "#767676", "#FFFFFF", "#00C853", 40, True)
    configuracion = Configuracion(apariencia=apariencia)
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion


def test_configuracion_antigua_sin_apariencia(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    impresion = OpcionesImpresion(equipo="10.0.0.5")
    guardar_configuracion(Configuracion(impresion=impresion), ruta)
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["apariencia"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion(impresion=impresion)


def test_imagen_de_fondo() -> None:
    imagen = np.full((4, 4, 3), 255, dtype=np.uint8)
    imagen[0, 0] = (0, 0, 255)  # rojo en BGR
    imagen[1, 1] = 0
    assert imagen_de_fondo(imagen, None, "#000000", 100)[0, 0].tolist() == [255, 0, 0]
    assert imagen_de_fondo(imagen, None, "#FFFFFF", 0).min() == 255
    assert imagen_de_fondo(imagen, None, "#000000", 50)[2, 2].tolist() == [128, 128, 128]
    for original in (imagen, 255 - imagen):  # el trazo se reconoce también sobre fondo oscuro
        tenida = imagen_de_fondo(original, "#FFFF00", "#000000", 100)
        assert tenida[1, 1].tolist() == [255, 255, 0]
        assert tenida[2, 2].tolist() == [0, 0, 0]
