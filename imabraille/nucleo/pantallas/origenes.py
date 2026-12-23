"""Lo que se puede ver en una pantalla: una gráfica de funciones o cualquier página dibujada.

Cada origen se dibuja de nuevo a la resolución de la pantalla; sus puntos no se reducen.
"""

from dataclasses import replace
from typing import Protocol

import numpy as np

from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.funciones.estado import GraficaTerminada, poner_encima
from imabraille.nucleo.funciones.grafica import dibujar
from imabraille.nucleo.funciones.ventana import Escala, con_misma_escala, crear_ventana
from imabraille.nucleo.microcapsulado import enlazar
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.vectorial import Vectorial, puntos_de

from .dibujo import Dibujo, sin_borrados
from .zona import DibujoPantalla, Mm, Unidad, Zona

# Pines libres alrededor de un dibujo entero, para que quepan los símbolos del borde.
MARGEN = 2
# Un dibujo más pequeño no se amplía hasta llenar la pantalla.
TAMANO_MIN_MM = 10.0


class Origen(Protocol):
    """Algo que se puede dibujar en una pantalla."""

    unidad: Unidad

    def contenido(self, pagina: Pagina) -> Zona:
        """La parte del original que tiene algo que ver."""

    def completa(self, pagina: Pagina) -> Zona:
        """La que se ve sin ampliar: todo el contenido, con las proporciones de la pantalla."""

    def dibujar(self, zona: Zona, pagina: Pagina) -> DibujoPantalla:
        """Esa parte del original, que tiene las proporciones de `completa`."""


class OrigenGrafica:
    """Gráfica de funciones, con su geometría si la tiene, sin los puntos editados a mano.

    Al ampliar se calcula otra vez en un rango menor, con sus propias marcas en los ejes.
    """

    unidad = Unidad.USUARIO

    def __init__(self, terminada: GraficaTerminada) -> None:
        self._terminada = terminada

    def contenido(self, pagina: Pagina) -> Zona:
        return self.completa(pagina)

    def completa(self, pagina: Pagina) -> Zona:
        estado = self._terminada.estado
        ventana = estado.ventana.construir(pagina)
        if estado.opciones.misma_escala:
            ventana = con_misma_escala(ventana, pagina)
        return Zona(ventana.x_min, ventana.x_max, ventana.y_min, ventana.y_max)

    def dibujar(self, zona: Zona, pagina: Pagina) -> DibujoPantalla:
        """Lanza `ErrorVentana` si en ese rango no se podría leer."""
        estado, previa = self._terminada.estado, self._terminada.grafica
        ventana = crear_ventana(zona.x_min, zona.x_max, zona.y_min, zona.y_max, pagina)
        grafica = dibujar(
            previa.modelo, self._terminada.estudios, ventana, estado.opciones, pagina,
            previa.regiones)
        if self._terminada.encima is not None:
            grafica, _ = poner_encima(
                grafica, self._terminada.encima.figura, len(estado.funciones))

        def a_mm(x: float, y: float) -> Mm:
            return tuple(grafica.escala.a_mm(np.array([x]), np.array([y]))[0].tolist())

        return DibujoPantalla(grafica.malla, a_mm, grafica.avisos)


def a_usuario(escala: Escala, x_mm: float, y_mm: float) -> tuple[float, float]:
    """Coordenadas de la gráfica en un sitio de su malla: la inversa de `Escala.a_mm`."""
    v = escala.ventana
    x0, y0 = escala.a_mm(np.array([v.x_min]), np.array([v.y_max]))[0].tolist()
    return (
        v.x_min + (x_mm - x0) / escala.mm_por_unidad_x,
        v.y_max - (y_mm - y0) / escala.mm_por_unidad_y)


class OrigenDibujo:
    """Cualquier página dibujada, por su geometría en mm y con la edición a mano.

    De un dibujo que no la guarda, como la hoja guía, se unen sus puntos vecinos.
    """

    unidad = Unidad.MM

    def __init__(self, hoja: PaginaGrafica, tabla: Tabla = Tabla.ESPANOL) -> None:
        malla, self._tabla = hoja.malla, tabla
        paso, activos = malla.pagina.distancia_mm, puntos_de(malla)
        vectorial = hoja.origen.vectorial or Vectorial()
        borrados = vectorial.generados - activos
        self._anadidos = enlazar(activos - vectorial.generados, paso, sueltos=True)
        vectorial = vectorial.vigente(malla)
        self._vectorial = replace(
            vectorial, trazos=tuple(sin_borrados(vectorial.trazos, borrados, malla)),
            sueltos=tuple(p for p in vectorial.sueltos if malla.mm_a_punto(*p) in activos))
        self._todo = Zona(0.0, (malla.columnas - 1) * paso, 0.0, (malla.filas - 1) * paso)

    def contenido(self, pagina: Pagina) -> Zona:
        v = self._vectorial
        partes = [
            *(t.mm for t in v.trazos), *(r.region.exterior for r in v.regiones), *self._anadidos,
            *([p] for p in (*v.sueltos, *(e.mm for e in (*v.simbolos, *v.claves))))]
        if not partes:
            return self._todo
        puntos = np.vstack([np.asarray(p, dtype=float) for p in partes])
        menor, mayor = puntos.min(axis=0), puntos.max(axis=0)
        if v.limites is not None:
            menor, mayor = np.maximum(menor, v.limites[:2]), np.minimum(mayor, v.limites[2:])
        return Zona(*(float(n) for n in (menor[0], mayor[0], menor[1], mayor[1])))

    def completa(self, pagina: Pagina) -> Zona:
        contenido = self.contenido(pagina)
        columnas, filas = pagina.columnas - 1, pagina.filas - 1
        por_pin = max(
            max(contenido.ancho, TAMANO_MIN_MM) / (columnas - 2 * MARGEN),
            max(contenido.alto, TAMANO_MIN_MM) / (filas - 2 * MARGEN))
        return Zona.con_centro(*contenido.centro, columnas * por_pin, filas * por_pin)

    def dibujar(self, zona: Zona, pagina: Pagina) -> DibujoPantalla:
        """Lanza `ErrorTraduccion` si no se pueden pasar las claves a braille."""
        return Dibujo(self._vectorial, self._anadidos, zona, pagina).dibujar(self._tabla)
