"""Prueba física de los gráficos en varias hojas: marco, diagonales y circunferencia en 2 × 2."""

from math import cos, pi, sin

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.hojas.ajustes import OpcionesMontaje
from imabraille.nucleo.hojas.division import Cuadricula, PaginaGrande
from imabraille.nucleo.hojas.montaje import Montaje, montar
from imabraille.nucleo.legibilidad.origen import Punto, Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

# Puntos libres entre el marco y el borde: en la esquina van la L y el número de la hoja.
BORDE = 12
# El marco queda más a la izquierda para que las diagonales no se crucen en la esquina de la hoja 4.
DESVIO = 24
SOLAPE_MM = 10.0


def prueba_hojas(hoja: Pagina) -> Montaje:
    """Instrucciones, guía y cuatro hojas. Las diagonales y la circunferencia cruzan los cortes."""
    pagina = PaginaGrande.para_hojas(hoja, Cuadricula(2, 2), SOLAPE_MM)
    malla, registro = MallaPuntos(pagina), Registro()
    f1, c1 = malla.filas - 1 - BORDE, malla.columnas - 1 - BORDE - DESVIO
    a, b, c, d = (BORDE, BORDE), (BORDE, c1), (f1, c1), (f1, BORDE)
    lineas = {
        "marco": [*segmento(a, b), *segmento(b, c), *segmento(c, d), *segmento(d, a)],
        "diagonal-1": segmento(a, c),
        "diagonal-2": segmento(d, b),
        "circunferencia": _circunferencia(malla.filas, malla.columnas - DESVIO),
    }
    for nombre, camino in lineas.items():
        malla = malla.con_puntos(camino)
        registro.linea(nombre, nombre, camino)
    grafica = PaginaGrafica(malla, origen=registro.mapa(malla))
    return montar(grafica, OpcionesMontaje(), Tabla.ESPANOL, "prueba")


def _circunferencia(filas: int, columnas: int) -> list[Punto]:
    """En el centro del marco, con un radio de un tercio del lado menor."""
    centro, radio = ((filas - 1) / 2, (columnas - 1) / 2), min(filas, columnas) / 3
    vertices = [
        (round(centro[0] + radio * sin(t * pi / 60)), round(centro[1] + radio * cos(t * pi / 60)))
        for t in range(121)]
    return [punto for una, otra in zip(vertices, vertices[1:]) for punto in segmento(una, otra)]
