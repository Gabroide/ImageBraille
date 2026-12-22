"""Origen de los puntos de una imagen o un dibujo importado, para la revisión de legibilidad."""

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.claves_graficas import ClavesDibujadas
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.legibilidad.origen import MapaOrigen, Registro
from imabraille.nucleo.linea import Linea
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.tramas import Texturas


def origen_de_imagen(
    detectadas: list[Linea], conversion: Conversion, claves: ClavesDibujadas, texturas: Texturas,
    malla: MallaPuntos, conservadas: list[Linea], encaje: Encaje,
) -> MapaOrigen:
    """De qué es cada punto. El número de cada línea es su posición en la detección, como en la lista."""
    caminos: dict[str, list[tuple[int, int]]] = {}
    for punto, identificadores in conversion.origen.items():
        for identificador in identificadores:
            caminos.setdefault(identificador, []).append(punto)
    registro = Registro(filtrable=True)
    for numero, linea in enumerate(detectadas, 1):
        if linea.identificador in caminos:
            registro.linea(
                linea.identificador, M_("la línea {numero}", numero=numero),
                caminos[linea.identificador], borrable=True)
    for linea in conservadas:
        registro.vectores.trazo(
            np.array([encaje.a_mm(x, y) for x, y in linea.puntos]),
            caminos.get(linea.identificador, ()), cerrado=linea.cerrada)
    registro.claves(claves)
    registro.tramas(texturas, malla)
    return registro.mapa(malla)
