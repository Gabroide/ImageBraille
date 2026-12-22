"""Líneas de las imágenes incrustadas en un dibujo, con la detección normal."""

from collections.abc import Iterable
from dataclasses import replace

from imabraille.nucleo.cancelacion import Comprobar
from imabraille.nucleo.importacion.modelo import ImagenIncrustada
from imabraille.nucleo.linea import Linea, detectar_lineas
from imabraille.nucleo.preproceso import OpcionesPreproceso, preprocesar
from imabraille.nucleo.rotulos.agrupacion import poner_a_fondo
from imabraille.nucleo.rotulos.modelo import Rectangulo
from imabraille.nucleo.trazado import ModoDeteccion


def lineas_incrustadas(
    incrustadas: Iterable[ImagenIncrustada], preproceso: OpcionesPreproceso, modo: ModoDeteccion,
    zonas: Iterable[Rectangulo], comprobar: Comprobar,
) -> list[Linea]:
    """Detecta cada imagen en su rectángulo, sin las `zonas`, y la lleva a su sitio del dibujo."""
    zonas = tuple(zonas)
    lineas = []
    for incrustada in incrustadas:
        x, y = incrustada.x, incrustada.y
        propias = [replace(zona, x=zona.x - x, y=zona.y - y) for zona in zonas]
        preparada = poner_a_fondo(preprocesar(incrustada.imagen, preproceso), propias)
        lineas += [
            replace(
                linea, identificador=f"{incrustada.identificador}/{linea.identificador}",
                puntos=tuple((px + x, py + y) for px, py in linea.puntos), capa=incrustada.capa)
            for linea in detectar_lineas(incrustada.imagen, preparada, modo, comprobar)]
    return lineas
