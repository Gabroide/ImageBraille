"""Geometría de una página, en mm, dibujada en los pines de una pantalla."""

from dataclasses import replace

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.funciones.estilos import PATRON_ASINTOTA, PATRONES, Patron, aplicar_patron
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.separacion import cerca
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, colocar
from imabraille.nucleo.geometria.recorte import Recorte
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.tramas import crear_texturas, mascara_de
from imabraille.nucleo.vectorial import Punto, TipoTrazo, TrazoVectorial, Vectorial, partes_en

from .zona import DibujoPantalla, Mm, Zona


class Dibujo:
    """La geometría de una página en la malla de la pantalla."""

    def __init__(
        self, vectorial: Vectorial, anadidos: list[tuple[Mm, Mm]], zona: Zona, pagina: Pagina
    ) -> None:
        self.vectorial, self.anadidos = vectorial, anadidos
        self.paso, self.malla = pagina.distancia_mm, MallaPuntos(pagina)
        lado = np.array([pagina.columnas - 1, pagina.filas - 1]) * self.paso
        self.esquina, self.escala = np.array([zona.x_min, zona.y_min]), lado[0] / zona.ancho
        menor, mayor = np.zeros(2), lado
        if vectorial.limites is not None:
            menor = np.maximum(menor, self._mm(vectorial.limites[:2]))
            mayor = np.minimum(mayor, self._mm(vectorial.limites[2:]))
        self.recorte = Recorte(menor - 1e-6, mayor + 1e-6)
        # Pines que no son del dibujo, sino de la hoja vecina.
        filas, columnas = np.indices(self.malla.matriz.shape) * self.paso
        self.fuera = ~(
            (columnas >= menor[0]) & (columnas <= mayor[0])
            & (filas >= menor[1]) & (filas <= mayor[1]))

    def dibujar(self, tabla: Tabla) -> DibujoPantalla:
        for trazo in self.vectorial.trazos:
            mm = self._mm(trazo.mm)
            # Lo que no llega a un pin, como una marca corta de un eje, se ve al ampliar.
            if np.ptp(mm, axis=0).max() >= self.paso - 1e-6:
                self._trazar(mm, trazo.cerrado, _patron(trazo.tipo))
        ocupado, sin_simbolo = self._simbolos()
        for segmento in self.anadidos:
            self._trazar(self._mm(segmento), False, PATRONES[Estilo.CONTINUA])
        claves = [
            ClaveGrafica(c.texto, *punto) for c in self.vectorial.claves
            if (punto := self._punto(c.mm)) is not None]
        dibujadas = dibujar_claves(self.malla, claves, tabla)
        self.malla, ocupado = dibujadas.malla, ocupado | dibujadas.zonas
        self._sueltos(ocupado)
        sin_trama = self._tramas(ocupado)
        avisos = list(dibujadas.avisos)
        if sin_simbolo:
            avisos.append(M_(
                "Símbolos que no caben y no se dibujan: {cuantos}. Amplíe la vista para verlos.",
                cuantos=sin_simbolo))
        if sin_trama:
            avisos.append(M_(
                "Regiones en las que no se nota la trama: {cuantas}. Amplíe la vista para verla.",
                cuantas=sin_trama))
        return DibujoPantalla(
            self.malla, lambda x, y: tuple(self._mm((x, y)).tolist()), tuple(avisos))

    def _mm(self, lugares: object) -> np.ndarray:
        """Del original a la pantalla."""
        return (np.asarray(lugares, dtype=float) - self.esquina) * self.escala

    def _punto(self, lugar: Mm) -> Punto | None:
        """El pin más cercano, o None si no está en la parte que se ve."""
        mm = self._mm(lugar)
        return self.malla.mm_a_punto(*mm) if self.recorte.dentro(mm) else None

    def _trazar(self, mm: np.ndarray, cerrado: bool, patron: Patron) -> None:
        for parte, sigue_cerrado in self.recorte.partes(mm, cerrado):
            for punto in aplicar_patron(recorrido_de_mm(parte, self.malla, sigue_cerrado), patron):
                self.malla.poner(*punto)

    def _simbolos(self) -> tuple[np.ndarray, int]:
        """Los pone y devuelve los pines que ocupan y cuántos no caben."""
        ocupado, faltan, juego = np.zeros_like(self.malla.matriz), 0, JuegoSimbolos()
        for simbolo in self.vectorial.simbolos:
            punto = self._punto(simbolo.mm)
            if punto is None:
                continue
            dibujo = getattr(juego, simbolo.tipo.name.lower())
            (fila, columna), radio = punto, dibujo.radio
            entero = (
                radio <= fila < self.malla.filas - radio
                and radio <= columna < self.malla.columnas - radio)
            if not entero or cerca(ocupado, punto, radio + 1):
                faltan += 1
                continue
            colocar(self.malla, dibujo, fila, columna)
            ocupado[fila - radio:fila + radio + 1, columna - radio:columna + radio + 1] = True
        return ocupado, faltan

    def _sueltos(self, ocupado: np.ndarray) -> None:
        """Los de la cuadrícula, si no tocan nada."""
        ocupado = ocupado | self.malla.matriz
        for lugar in self.vectorial.sueltos:
            punto = self._punto(lugar)
            if punto is not None and not cerca(ocupado, punto, 1):
                self.malla.poner(*punto)

    def _tramas(self, ocupado: np.ndarray) -> int:
        """Rellena las regiones y devuelve en cuántas de las que se ven no se nota la trama."""
        regiones = [
            replace(
                r.region, identificador=str(i), exterior=self._poligono(r.region.exterior),
                huecos=tuple(map(self._poligono, r.region.huecos)))
            for i, r in enumerate(self.vectorial.regiones)]
        visibles = [r for r in regiones if (mascara_de(r, self.malla) & ~self.fuera).any()]
        texturas = crear_texturas(visibles, self.malla, ocupado | self.fuera)
        self.malla = self.malla.con_puntos(texturas.puntos)
        return len(texturas.pequenas)

    def _poligono(self, vertices: tuple[Mm, ...]) -> tuple[Mm, ...]:
        return tuple(map(tuple, self._mm(vertices).tolist()))


def _patron(tipo: TipoTrazo) -> Patron:
    return PATRON_ASINTOTA if tipo is TipoTrazo.ASINTOTA else PATRONES[Estilo[tipo.name]]


def sin_borrados(
    trazos: tuple[TrazoVectorial, ...], borrados: frozenset[Punto], malla: MallaPuntos
) -> list[TrazoVectorial]:
    """Las líneas, cortadas donde se han borrado sus puntos a mano en `malla`."""
    if not borrados:
        return list(trazos)
    cerca_de_borrado = np.zeros(malla.matriz.shape, np.uint8)
    cerca_de_borrado[tuple(zip(*borrados))] = 1
    # La línea exacta puede pasar más cerca del punto de al lado.
    cerca_de_borrado = cv2.dilate(cerca_de_borrado, np.ones((3, 3), np.uint8)).astype(bool)
    quedan = malla.matriz | ~cerca_de_borrado
    cortados = []
    for trazo in trazos:
        mm = np.vstack([trazo.mm, trazo.mm[:1]]) if trazo.cerrado else trazo.mm
        partes = partes_en(mm, quedan, malla.pagina.distancia_mm)
        entero = len(partes) == 1 and np.allclose(partes[0][[0, -1]], mm[[0, -1]])
        cortados += [trazo] if entero else [
            replace(trazo, mm=parte, cerrado=False) for parte in partes]
    return cortados
