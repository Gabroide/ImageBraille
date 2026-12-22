"""Hoja guía: el gráfico completo reducido, con los límites y los números de las hojas."""

from collections.abc import Callable

import numpy as np
from skimage.morphology import skeletonize

from imabraille.i18n import M_, Mensaje
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.funciones.estilos import PATRONES, aplicar_patron
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.legibilidad.origen import Clase, Elemento, Punto, Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

from .division import Division, Hoja
from .marcas import SITIO_NUMERO, con_margen, dibujo_numero

# Puntos libres hasta el borde de la hoja, para que no se corte nada.
_BORDE = 1


def hoja_guia(
    grafica: PaginaGrafica, division: Division, hoja: Pagina, tabla: Tabla
) -> tuple[PaginaGrafica, tuple[Mensaje, ...]]:
    """La guía y los avisos de los números que no caben.

    Solo lleva las líneas, también las editadas a mano: reducidas, las tramas y las claves no se
    reconocen. Los límites se interrumpen junto al dibujo. Lanza `ErrorTraduccion`.
    """
    grande, malla = grafica.malla, MallaPuntos(hoja)
    escala = min(
        (malla.filas - 1 - 2 * _BORDE) / (grande.filas - 1),
        (malla.columnas - 1 - 2 * _BORDE) / (grande.columnas - 1))

    def reducir(fila: int, columna: int) -> Punto:
        return round(fila * escala) + _BORDE, round(columna * escala) + _BORDE

    caminos: dict[Elemento, set[Punto]] = {}
    for punto, elementos in grafica.origen.vigente(grande).puntos.items():
        for elemento in elementos:
            if elemento.clase is Clase.LINEA:
                caminos.setdefault(elemento, set()).add(reducir(*punto))
    lineas = np.zeros_like(malla.matriz)
    for camino in caminos.values():
        for punto in camino:
            lineas[punto] = True
    lineas = skeletonize(lineas)  # al reducir, los puntos de una línea se amontonan
    puntos, dibujo = lineas.copy(), con_margen(lineas)

    registro = Registro()
    for elemento, camino in caminos.items():
        registro.linea(
            elemento.identificador, elemento.nombre, [p for p in camino if lineas[p]],
            apartada=elemento.apartada)
    ultima_fila, ultima_columna = grande.filas - 1, grande.columnas - 1
    limites = [
        ((0, c), (ultima_fila, c)) for c in (0, *division.cortes_columnas, ultima_columna)]
    limites += [
        ((f, 0), (f, ultima_columna)) for f in (0, *division.cortes_filas, ultima_fila)]
    for inicio, fin in limites:
        camino = segmento(reducir(*inicio), reducir(*fin))
        registro.linea("limites", M_("los límites de las hojas"), camino, apartada=True)
        for punto in aplicar_patron(camino, PATRONES[Estilo.DISCONTINUA]):
            puntos[punto] |= not dibujo[punto]

    avisos = []
    for parte in division.hojas:
        numero = _colocar_numero(
            con_margen(puntos), dibujo_numero(parte.numero, hoja.distancia_mm, tabla),
            *_esquinas(parte, division, reducir(ultima_fila, ultima_columna), reducir))
        if numero is None:
            avisos.append(M_(
                "En la hoja guía no cabe el número de la hoja {hoja}.", hoja=parte.numero))
            continue
        registro.marca(numero)
        for punto in numero:
            puntos[punto] = True
    malla = malla.con_puntos(np.argwhere(puntos).tolist())
    return PaginaGrafica(malla, origen=registro.mapa(malla)), tuple(avisos)


def _esquinas(
    parte: Hoja, division: Division, ultima: Punto, reducir: Callable[[int, int], Punto]
) -> tuple[Punto, Punto]:
    """Primera y última esquina de una hoja en la guía, de límite a límite."""
    siguiente_fila = division.hoja(parte.fila + 1, parte.columna)
    siguiente_columna = division.hoja(parte.fila, parte.columna + 1)
    fila = ultima[0] if siguiente_fila is None else reducir(siguiente_fila.zona.fila0, 0)[0]
    columna = (
        ultima[1] if siguiente_columna is None else reducir(0, siguiente_columna.zona.columna0)[1])
    return reducir(parte.zona.fila0, parte.zona.columna0), (fila, columna)


def _colocar_numero(
    ocupados: np.ndarray, signo: np.ndarray, inicio: Punto, fin: Punto
) -> set[Punto] | None:
    """El número en el hueco más cercano a la esquina superior izquierda de su hoja."""
    alto, ancho = signo.shape
    lugares = [
        (fila, columna)
        for fila in range(inicio[0] + SITIO_NUMERO, fin[0] - alto)
        for columna in range(inicio[1] + SITIO_NUMERO, fin[1] - ancho)]
    for fila, columna in sorted(lugares, key=lambda p: (p[0] + p[1], p)):
        if not ocupados[fila:fila + alto, columna:columna + ancho].any():
            return {(fila + f, columna + c) for f, c in np.argwhere(signo).tolist()}
    return None
