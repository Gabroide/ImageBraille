"""Dibujo de los sectores y agrupación de los pequeños en «Otros»."""

import math
from collections.abc import Sequence

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.funciones.simbolos import Posicion
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO, enumerar, mascara_de

from .datos import Datos, Serie
from .lienzo import Lienzo, NoDibujable

MAX_SECTORES = 6
PARTE_MIN = 0.05
OTROS = "Otros"
PASO_ARCO_MM = 0.5
# Alrededor del círculo, en puntos, si alguna clave no cabe dentro de su sector.
SITIO_CLAVES = 8
# Desde el centro de una clave: su celda y 2 puntos vacíos.
RADIO_CLAVE = 3
# Desde el arco hasta donde acaba la guía de una clave de fuera.
FUERA = 2
# Dónde se prueba la clave de un sector, en partes del radio.
_PARTES_RADIO = (0.65, 0.7, 0.6, 0.75, 0.55, 0.8, 0.5)


def sin_ceros(datos: Datos) -> tuple[Datos, tuple[str, ...]]:
    """Datos con solo las categorías que tienen sector, y las que no.

    Lanza `NoDibujable` si no se pueden representar como partes de un total.
    """
    valores = datos.series[0].valores
    negativas = [c for c, v in zip(datos.categorias, valores) if v < 0]
    if negativas:
        raise NoDibujable(M_(
            "Un gráfico de sectores no admite valores negativos: {categorias}.",
            categorias=enumerar(negativas)))
    if not any(valores):
        raise NoDibujable(M_("Todos los valores son 0 y no hay sectores que dibujar."))
    quedan = [i for i, v in enumerate(valores) if v > 0]
    return _elegir(datos, quedan), tuple(c for c, v in zip(datos.categorias, valores) if v == 0)


def para_agrupar(valores: Sequence[float]) -> tuple[int, ...]:
    """Posiciones de los sectores que conviene reunir en «Otros».

    Son los menores del 5 % y, si aun así hay más de los que caben, los siguientes.
    """
    total = math.fsum(valores)
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    cuantos = sum(v / total < PARTE_MIN - 1e-12 for v in valores)
    if len(valores) > MAX_SECTORES:
        cuantos = max(cuantos, len(valores) - MAX_SECTORES + 1)
    return tuple(sorted(orden[:min(cuantos, len(valores) - 1)]))


def agrupar(datos: Datos, posiciones: Sequence[int]) -> Datos:
    """Reúne esas categorías en una última, «Otros»."""
    quedan = [i for i in range(len(datos.categorias)) if i not in posiciones]
    resto = _elegir(datos, quedan)
    suma = math.fsum(datos.series[0].valores[i] for i in posiciones)
    return Datos(
        (*resto.categorias, OTROS),
        (Serie(datos.series[0].nombre, (*resto.series[0].valores, suma)),),
        datos.nombre_categorias)


def _elegir(datos: Datos, posiciones: Sequence[int]) -> Datos:
    serie = datos.series[0]
    return Datos(
        tuple(datos.categorias[i] for i in posiciones),
        (Serie(serie.nombre, tuple(serie.valores[i] for i in posiciones)),),
        datos.nombre_categorias)


def dibujar_sectores(lienzo: Lienzo, datos: Datos) -> None:
    """Desde arriba y en el sentido de las agujas del reloj, cada uno con su clave."""
    valores = datos.series[0].valores
    if len(valores) > MAX_SECTORES:
        raise NoDibujable(M_(
            "Hay {cuantos} sectores y al tacto se distinguen {maximo} como máximo. "
            "Reúna los menores en «{otros}» o use un gráfico de barras.",
            cuantos=len(valores), maximo=MAX_SECTORES, otros=M_(OTROS)))
    circulo = _Circulo(lienzo, datos, 0)
    claves = circulo.claves()
    if None in claves:
        circulo = _Circulo(lienzo, datos, SITIO_CLAVES)
        claves = circulo.claves()
    lienzo.polilineas += circulo.lineas
    lienzo.poner(p for recorrido in circulo.recorridos for p in recorrido)
    for recorrido, mm in zip(circulo.recorridos, circulo.lineas):
        lienzo.apuntar_linea(recorrido)
        lienzo.registro.vectores.trazo(mm, recorrido)
    lienzo.poner_claves([c or circulo.junto_al_arco(i) for i, c in enumerate(claves)])
    lienzo.avisos += lienzo.rellenar(circulo.regiones).avisos


class _Circulo:
    """Círculo centrado en la página que deja `sitio` puntos a su alrededor."""

    def __init__(self, lienzo: Lienzo, datos: Datos, sitio: int) -> None:
        self.malla = lienzo.malla
        self.distancia = lienzo.pagina.distancia_mm
        self.centro = (self.malla.filas - 1) // 2, (self.malla.columnas - 1) // 2
        self.radio = min(self.centro) - sitio
        valores = datos.series[0].valores
        sumas = np.concatenate([[0.0], np.cumsum(valores)])
        self.angulos = sumas / sumas[-1] * 2 * math.pi
        arcos = [self._arco(a, b) for a, b in zip(self.angulos, self.angulos[1:])]
        centro = self._mm(0, 0)
        # Un solo sector es el círculo entero, sin líneas de radio.
        self.lineas = [np.vstack(arcos)]
        radios = [np.array([centro, arco[0]]) for arco in arcos] if len(arcos) > 1 else []
        self.recorridos = [
            recorrido_de_mm(self.lineas[0], self.malla, cerrada=True),
            *(recorrido_de_mm(radio, self.malla) for radio in radios)]
        self.lineas += radios
        self.regiones = [
            Region(
                f"sector-{i}",
                tuple((float(x), float(y)) for x, y in ([centro, *arco] if radios else arco)),
                nombre=nombre, trama=ORDEN_AUTOMATICO[i], origen=OrigenRegion.GRAFICA)
            for i, (nombre, arco) in enumerate(zip(datos.categorias, arcos))]

    def _mm(self, angulo: float, radio: float) -> tuple[float, float]:
        """Punto a `radio` distancias del centro; el ángulo 0 es hacia arriba."""
        fila, columna = self.centro
        return (
            (columna + radio * math.sin(angulo)) * self.distancia,
            (fila - radio * math.cos(angulo)) * self.distancia)

    def _arco(self, desde: float, hasta: float) -> np.ndarray:
        pasos = math.ceil((hasta - desde) * self.radio * self.distancia / PASO_ARCO_MM)
        return np.array([self._mm(a, self.radio) for a in np.linspace(desde, hasta, pasos + 2)])

    def _punto(self, numero: int, radio: float) -> Posicion:
        """Punto de la malla en el centro del sector, a esa distancia del centro."""
        medio = (self.angulos[numero] + self.angulos[numero + 1]) / 2
        x, y = self._mm(medio, radio)
        return round(y / self.distancia), round(x / self.distancia)

    def claves(self) -> list[Posicion | None]:
        """Lugar de la clave dentro de cada sector, o None si no cabe."""
        lineas = np.zeros((self.malla.filas, self.malla.columnas), dtype=bool)
        for recorrido in self.recorridos:
            lineas[tuple(zip(*recorrido))] = True
        lugares: list[Posicion | None] = []
        for numero, region in enumerate(self.regiones):
            libre = mascara_de(region, self.malla) & ~lineas
            lugares.append(next((
                (f, c) for f, c in (self._punto(numero, p * self.radio) for p in _PARTES_RADIO)
                if libre[
                    f - RADIO_CLAVE:f + RADIO_CLAVE + 1, c - RADIO_CLAVE:c + RADIO_CLAVE + 1].all()
            ), None))
        return lugares

    def junto_al_arco(self, numero: int) -> Posicion:
        """Lugar, fuera del círculo, al que se refiere la clave que no cabe dentro."""
        return self._punto(numero, self.radio + FUERA)
