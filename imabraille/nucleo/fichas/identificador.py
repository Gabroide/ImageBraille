"""Número del ejercicio en la página de su gráfico."""

from dataclasses import replace

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.hojas.marcas import con_margen, dibujo_numero
from imabraille.nucleo.legibilidad.origen import Clase, Elemento, Punto

from .modelo import ErrorFicha

ELEMENTO = Elemento(Clase.SIMBOLO, "numero-de-ejercicio")


def identificar(grafica: PaginaGrafica, numero: int, tabla: Tabla) -> PaginaGrafica:
    """Pone el número como en las hojas de un montaje, sin tocar el dibujo.

    Va en la esquina superior izquierda; si está ocupada, en otra o en el primer hueco que haya.
    Lanza `ErrorFicha` si no hay ninguno y `ErrorTraduccion` si no se puede pasar a braille.
    """
    malla = grafica.malla
    dibujo = dibujo_numero(numero, malla.pagina.distancia_mm, tabla)
    sitio = _buscar(con_margen(malla.matriz), dibujo.shape)
    if sitio is None:
        raise ErrorFicha(M_(
            "El gráfico no deja sitio para el número del ejercicio. Reduzca el dibujo."))
    puntos = frozenset(
        (sitio[0] + f, sitio[1] + c) for f, c in np.argwhere(dibujo).tolist())
    origen = grafica.origen.vigente(malla)
    return replace(grafica, malla=malla.con_puntos(puntos), origen=replace(
        origen, puntos={**origen.puntos, **dict.fromkeys(puntos, frozenset({ELEMENTO}))},
        en_borde=origen.en_borde | puntos))


def _buscar(ocupado: np.ndarray, forma: tuple[int, int]) -> Punto | None:
    """Esquina superior izquierda de un hueco de esa forma."""
    if any(lado > total for lado, total in zip(forma, ocupado.shape)):
        return None
    libres = ~np.lib.stride_tricks.sliding_window_view(ocupado, forma).any(axis=(2, 3))
    abajo, derecha = (total - 1 for total in libres.shape)
    esquinas = ((0, 0), (0, derecha), (abajo, 0), (abajo, derecha))
    huecos = [e for e in esquinas if libres[e]] or np.argwhere(libres)[:1].tolist()
    return tuple(huecos[0]) if huecos else None
