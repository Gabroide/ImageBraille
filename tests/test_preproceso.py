"""Preproceso con imágenes sintéticas: inversión, umbrales y bordes."""

import numpy as np
import pytest

from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral, preprocesar


def _dibujo(fondo: int, trazo: int) -> np.ndarray:
    """Imagen gris de 100 × 100 con una cruz de 6 px de grosor."""
    imagen = np.full((100, 100), fondo, np.uint8)
    imagen[47:53, 10:90] = trazo
    imagen[10:90, 47:53] = trazo
    return imagen


def _mascara_cruz() -> np.ndarray:
    return _dibujo(0, 255) == 255


def _es_la_cruz(binaria: np.ndarray) -> bool:
    """La mediana de 3 px solo cambia las 8 esquinas salientes y las 4 entrantes."""
    return int(((binaria == 255) != _mascara_cruz()).sum()) <= 12


def test_fondo_claro_no_se_invierte() -> None:
    resultado = preprocesar(_dibujo(240, 20))
    assert not resultado.invertida
    assert _es_la_cruz(resultado.binaria)


def test_fondo_oscuro_se_invierte_automaticamente() -> None:
    resultado = preprocesar(_dibujo(15, 230))
    assert resultado.invertida
    assert np.median(resultado.gris) > 200
    assert _es_la_cruz(resultado.binaria)


def test_inversion_forzada() -> None:
    resultado = preprocesar(_dibujo(240, 20), OpcionesPreproceso(invertir=True))
    assert resultado.invertida
    assert (resultado.binaria == 255).sum() > (resultado.binaria == 0).sum()


def test_imagen_en_color() -> None:
    color = np.dstack([_dibujo(240, 20)] * 3)
    resultado = preprocesar(color)
    assert _es_la_cruz(resultado.binaria)


@pytest.mark.parametrize("umbral", list(Umbral))
def test_umbrales_separan_el_trazo(umbral: Umbral) -> None:
    opciones = OpcionesPreproceso(umbral=umbral, umbral_manual=100)
    binaria = preprocesar(_dibujo(240, 20), opciones).binaria
    assert binaria.dtype == np.uint8
    assert set(np.unique(binaria)) <= {0, 255}
    cruz = _mascara_cruz()
    assert (binaria[cruz] == 255).mean() > 0.95
    assert (binaria[~cruz] == 0).mean() > 0.95


def test_suavizado_quita_ruido_aislado() -> None:
    imagen = _dibujo(240, 20)
    imagen[2:40:4, 2:40:4] = 0  # píxeles negros aislados, lejos de la cruz
    limpia = preprocesar(imagen, OpcionesPreproceso(suavizado_px=3)).binaria
    assert _es_la_cruz(limpia)
    sucia = preprocesar(imagen, OpcionesPreproceso(suavizado_px=0)).binaria
    assert (sucia == 255).sum() > (limpia == 255).sum()


def test_bordes_de_canny_en_el_contorno() -> None:
    bordes = preprocesar(_dibujo(240, 20)).bordes
    assert set(np.unique(bordes)) <= {0, 255}
    assert bordes.any()
    assert not bordes[:5].any() and not bordes[:, :5].any()
    assert not bordes[49:51, 30:40].any()  # el interior del trazo no es borde


@pytest.mark.parametrize(
    "parametros",
    [
        {"suavizado_px": 4},
        {"suavizado_px": 1},
        {"umbral_manual": 300},
        {"bloque_adaptativo_px": 10},
        {"canny_bajo": 200, "canny_alto": 100},
    ],
)
def test_opciones_no_validas(parametros: dict) -> None:
    with pytest.raises(ValueError):
        OpcionesPreproceso(**parametros)
