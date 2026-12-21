"""Conversión de líneas a la malla: sin huecos, sin escalones dobles y avisos."""

import numpy as np
import pytest

from imabraille.nucleo.conversion import convertir, recorrido_de_mm
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.linea import Color, Linea, Orientacion
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)
# 0,5 mm por píxel sin desplazamiento: 4 px por punto de la malla.
ENCAJE = Encaje(mm_por_px=0.5, desplazamiento_x_mm=0.0, desplazamiento_y_mm=0.0)


def hacer(identificador: str, puntos: list[tuple[int, int]], cerrada: bool = False) -> Linea:
    return Linea(
        identificador=identificador,
        puntos=tuple(puntos),
        cerrada=cerrada,
        longitud_px=0.0,
        grosor_px=3.0,
        contraste=60.0,
        color=Color.NEGRO_GRIS,
        orientacion=Orientacion.CURVA,
        exterior=True,
    )


def densa(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Polilínea píxel a píxel, como la de un esqueleto."""
    n = max(abs(x1 - x0), abs(y1 - y0))
    return [(round(x0 + (x1 - x0) * t / n), round(y0 + (y1 - y0) * t / n)) for t in range(n + 1)]


def comprobar_trazo_fino(puntos: set[tuple[int, int]]) -> None:
    """Conexo en 8 direcciones y sin ningún bloque 2 × 2 (escalón doble)."""
    pendientes, vistos = [next(iter(puntos))], set()
    while pendientes:
        f, c = pendientes.pop()
        if (f, c) in vistos:
            continue
        vistos.add((f, c))
        pendientes += [(f + i, c + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if (f + i, c + j) in puntos]
    assert vistos == puntos, "hay huecos"
    for f, c in puntos:
        for df, dc in ((-1, -1), (-1, 0), (0, -1), (0, 0)):
            bloque = {(f + df + i, c + dc + j) for i in (0, 1) for j in (0, 1)}
            assert len(bloque & puntos) <= 2, f"escalón doble junto a {f},{c}"


def puntos_de(conversion: object) -> set[tuple[int, int]]:
    return {(int(f), int(c)) for f, c in zip(*np.nonzero(conversion.malla.matriz))}


@pytest.mark.parametrize(
    ("x0", "y0", "x1", "y1", "esperados"),
    [
        (0, 40, 200, 40, 51),  # horizontal
        (40, 0, 40, 200, 51),  # vertical
        (0, 0, 200, 200, 51),  # diagonal de 45°
    ],
)
def test_rectas_sin_huecos(x0: int, y0: int, x1: int, y1: int, esperados: int) -> None:
    conversion = convertir([hacer("a", densa(x0, y0, x1, y1))], ENCAJE, PAGINA)
    puntos = puntos_de(conversion)
    assert len(puntos) == esperados
    comprobar_trazo_fino(puntos)


@pytest.mark.parametrize(("x1", "y1"), [(200, 70), (70, 200), (200, 130), (130, 13)])
def test_oblicuas_finas(x1: int, y1: int) -> None:
    conversion = convertir([hacer("a", densa(0, 0, x1, y1))], ENCAJE, PAGINA)
    comprobar_trazo_fino(puntos_de(conversion))


def test_circulo_cerrado_fino() -> None:
    angulos = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    circulo = [(round(150 + 80 * np.cos(a)), round(150 + 80 * np.sin(a))) for a in angulos]
    conversion = convertir([hacer("a", circulo, cerrada=True)], ENCAJE, PAGINA)
    puntos = puntos_de(conversion)
    comprobar_trazo_fino(puntos)
    assert 90 < len(puntos) < 130  # perímetro ≈ 2π · 20 puntos


def test_origen_y_avisos() -> None:
    lineas = [
        hacer("arriba", densa(0, 40, 200, 40)),
        hacer("abajo", densa(0, 48, 200, 48)),  # dos puntos más abajo: un hueco
        hacer("lejos", densa(0, 120, 200, 120)),
    ]
    conversion = convertir(lineas, ENCAJE, PAGINA)
    assert conversion.origen[(10, 5)] == {"arriba"}
    assert conversion.origen[(12, 5)] == {"abajo"}
    assert [a.lineas for a in conversion.avisos] == [("arriba", "abajo")]
    assert conversion.avisos[0].puntos == 51


def test_cruce_sin_aviso_y_punto_compartido() -> None:
    lineas = [hacer("h", densa(0, 100, 200, 100)), hacer("v", densa(100, 0, 100, 200))]
    conversion = convertir(lineas, ENCAJE, PAGINA)
    assert conversion.origen[(25, 25)] == {"h", "v"}
    assert conversion.avisos == ()


def test_una_punta_estrecha_no_se_borra() -> None:
    ida_y_vuelta = np.array([[20.0, 60.0], [20.0, 20.0], [20.0, 60.0]])
    recorrido = recorrido_de_mm(ida_y_vuelta, MallaPuntos(PAGINA))
    assert set(recorrido) == {(fila, 10) for fila in range(10, 31)}


def test_vertices_fuera_se_recortan() -> None:
    conversion = convertir([hacer("a", [(-50, 40), (5000, 40)])], ENCAJE, PAGINA)
    puntos = puntos_de(conversion)
    assert len(puntos) == PAGINA.columnas
    comprobar_trazo_fino(puntos)
