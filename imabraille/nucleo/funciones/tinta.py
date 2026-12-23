"""Imagen en tinta de la gráfica, para el profesorado, con los ejes numerados."""

import math

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.geometria.definicion import puntos_de
from imabraille.nucleo.geometria.elementos import Punto, Rotulo
from imabraille.nucleo.geometria.figura import FiguraTactil
from imabraille.nucleo.geometria.nombres import en_mm
from imabraille.nucleo.geometria.recorte import Recorte
from .grafica import GraficaTactil
from .puntos import nombre_simbolo
from .ventana import marcas

ANCHO_PX, ALTO_PX = 1240, 1754  # A4 vertical a 150 ppp
MIN_PX = 200
_MARGEN = 0.09  # del lado menor: caben los números y las flechas
_LETRA = cv2.FONT_HERSHEY_SIMPLEX
_FRACCION = 4  # bits de precisión por debajo del píxel
_BLANCO, _NEGRO = (255, 255, 255), (0, 0, 0)
_GRIS, _AZUL, _ROJO = (90, 90, 90), (160, 60, 0), (0, 0, 180)  # BGR


def dibujar_tinta(
    grafica: GraficaTactil, ancho: int = ANCHO_PX, alto: int = ALTO_PX,
    encima: FiguraTactil | None = None,
) -> bytes:
    """PNG de ese tamaño con la misma ventana y proporciones que la gráfica táctil.

    `encima` es la geometría que comparte sus ejes.
    """
    if min(ancho, alto) < MIN_PX:
        raise ValueError(
            M_("La imagen debe medir al menos {min_px} píxeles de lado", min_px=MIN_PX))
    return _Tinta(grafica, ancho, alto).png(encima)


class _Tinta:
    def __init__(self, grafica: GraficaTactil, ancho: int, alto: int) -> None:
        self._g, self._v = grafica, grafica.escala.ventana
        self._imagen = np.full((alto, ancho, 3), 255, np.uint8)
        lado = min(ancho, alto)
        self._margen = _MARGEN * lado
        self._letra = 0.6 * lado / 1000
        self._fino = max(1, round(lado / 500))
        self._marca = 3 * self._fino
        v = self._v
        esquinas = grafica.escala.a_mm(
            np.array([v.x_min, v.x_max]), np.array([v.y_max, v.y_min])
        )
        util = np.array([ancho, alto]) - 2 * self._margen
        self._px_por_mm = float((util / (esquinas[1] - esquinas[0])).min())
        self._centro_mm = esquinas.mean(axis=0)
        self._centro_px = np.array([ancho, alto]) / 2

    def png(self, encima: FiguraTactil | None) -> bytes:
        self._ejes()
        self._numeros()
        for asintota in self._g.asintotas:
            self._discontinua(self._a_px(asintota.mm))
        for trozo in self._g.curva:
            self._linea(self._a_px(trozo), _AZUL, 2 * self._fino)
        if encima is not None:
            self._geometria(encima)
        for punto in self._g.puntos:
            self._punto(nombre_simbolo(punto), self._px(punto.x.aproximado, punto.y.aproximado))
        correcto, datos = cv2.imencode(".png", self._imagen)
        if not correcto:
            raise ValueError(M_("No se puede crear la imagen PNG"))
        return datos.tobytes()

    def _geometria(self, figura: FiguraTactil) -> None:
        """Líneas, puntos con nombre y rótulos, si la letra de OpenCV los tiene."""
        recorte = Recorte.de_escala(self._g.escala)
        for trazo in (t for suyos in figura.trazos for t in suyos):
            for mm, cerrado in recorte.partes(trazo.mm, trazo.cerrado):
                self._linea(self._a_px(np.vstack([mm, mm[:1]]) if cerrado else mm), _NEGRO, self._fino)
        lado = np.array([1, -1]) * 8 * self._fino
        for elemento in figura.figura.elementos:
            for punto in (elemento,) if isinstance(elemento, Rotulo) else puntos_de(elemento):
                mm = en_mm(punto, self._g.escala)
                if not recorte.dentro(mm):
                    continue
                texto = punto.texto if isinstance(punto, Rotulo) else punto.nombre
                if isinstance(punto, Punto):
                    self._punto("incluido", self._a_px(mm))
                if texto.isascii():
                    self._rotulo(texto, self._a_px(mm) + lado)

    def _a_px(self, mm: np.ndarray) -> np.ndarray:
        return (mm - self._centro_mm) * self._px_por_mm + self._centro_px

    def _px(self, x: float, y: float) -> np.ndarray:
        return self._a_px(self._g.escala.a_mm(np.array([x]), np.array([y])))[0]

    def _linea(self, px: np.ndarray, color: tuple[int, int, int], grosor: int) -> None:
        puntos = np.round(px * 2**_FRACCION).astype(np.int32)
        cv2.polylines(self._imagen, [puntos], False, color, grosor, cv2.LINE_AA, _FRACCION)

    def _discontinua(self, px: np.ndarray) -> None:
        largo = float(np.linalg.norm(px[1] - px[0]))
        raya = 8 * self._fino
        direccion = (px[1] - px[0]) / largo
        for inicio in np.arange(0, largo, 2 * raya):
            extremos = np.array([inicio, min(inicio + raya, largo)])
            self._linea(px[0] + extremos[:, None] * direccion, _ROJO, self._fino)

    def _punto(self, simbolo: str, px: np.ndarray) -> None:
        centro = (round(px[0]), round(px[1]))
        radio = 4 * self._fino
        if simbolo == "notable":
            cv2.drawMarker(
                self._imagen, centro, _NEGRO, cv2.MARKER_TILTED_CROSS, 3 * radio, 2 * self._fino
            )
            return
        relleno = _NEGRO if simbolo == "incluido" else _BLANCO
        cv2.circle(self._imagen, centro, radio, relleno, cv2.FILLED, cv2.LINE_AA)
        cv2.circle(self._imagen, centro, radio, _NEGRO, self._fino, cv2.LINE_AA)

    def _ejes(self) -> None:
        """Ejes con flecha, letra y marcas."""
        v, e = self._v, self._g.escala
        x_eje, y_eje = e.x_del_eje_y, e.y_del_eje_x
        salida = 0.4 * self._margen
        for desde, hasta, sentido, letra in (
            (self._px(v.x_min, y_eje), self._px(v.x_max, y_eje), np.array([1.0, 0.0]), "x"),
            (self._px(x_eje, v.y_min), self._px(x_eje, v.y_max), np.array([0.0, -1.0]), "y"),
        ):
            punta = hasta + salida * sentido
            atras, lado = punta - 5 * self._fino * sentido, self._marca * sentido[::-1]
            self._linea(np.array([desde, punta]), _GRIS, self._fino)
            self._linea(np.array([atras - lado, punta, atras + lado]), _GRIS, self._fino)
            self._rotulo(letra, punta + salida * sentido)
        for k in marcas(v.x_min, v.x_max, v.paso_x):
            lados = np.array([[0, -self._marca], [0, self._marca]])
            self._linea(self._px(k * v.paso_x, y_eje) + lados, _GRIS, self._fino)
        for k in marcas(v.y_min, v.y_max, v.paso_y):
            lados = np.array([[-self._marca, 0], [self._marca, 0]])
            self._linea(self._px(x_eje, k * v.paso_y) + lados, _GRIS, self._fino)

    def _numeros(self) -> None:
        """Números de las marcas, salvo los que se tocarían. El 0 del origen se pone una vez."""
        v, e = self._v, self._g.escala
        x_eje, y_eje = e.x_del_eje_y, e.y_del_eje_x
        origen = x_eje == 0 and y_eje == 0
        alto = self._medir("0")[1]
        en_x = {k: _numero(k * v.paso_x) for k in marcas(v.x_min, v.x_max, v.paso_x)}
        en_y = {k: _numero(k * v.paso_y) for k in marcas(v.y_min, v.y_max, v.paso_y)}
        ancho = max((self._medir(n)[0] for n in en_x.values()), default=0)
        cada_x = _cada(ancho + alto, v.paso_x * e.mm_por_unidad_x * self._px_por_mm)
        cada_y = _cada(2 * alto, v.paso_y * e.mm_por_unidad_y * self._px_por_mm)
        for k, numero in en_x.items():
            if k % cada_x == 0 and not (origen and k == 0):
                abajo = np.array([0, self._marca + alto])
                self._rotulo(numero, self._px(k * v.paso_x, y_eje) + abajo)
        for k, numero in en_y.items():
            if k % cada_y == 0 and not (origen and k == 0):
                izquierda = np.array([self._marca + (alto + self._medir(numero)[0]) / 2, 0])
                self._rotulo(numero, self._px(x_eje, k * v.paso_y) - izquierda)
        if origen:
            self._rotulo("0", self._px(0, 0) + np.array([-1, 1]) * (self._marca + alto))

    def _medir(self, rotulo: str) -> tuple[int, int]:
        return cv2.getTextSize(rotulo, _LETRA, self._letra, self._fino)[0]

    def _rotulo(self, rotulo: str, centro: np.ndarray) -> None:
        ancho, alto = self._medir(rotulo)
        esquina = (round(centro[0] - ancho / 2), round(centro[1] + alto / 2))
        cv2.putText(
            self._imagen, rotulo, esquina, _LETRA, self._letra, _NEGRO, self._fino, cv2.LINE_AA
        )


def _numero(valor: float) -> str:
    """Con coma y sin signos que no estén en la letra de OpenCV."""
    return f"{valor:.10g}".replace(".", ",")


def _cada(necesario: float, disponible: float) -> int:
    """Cada cuántas marcas se pone un número para que no se toquen."""
    minimo = math.ceil(necesario / disponible)
    return next((n for n in (1, 2, 5, 10) if n >= minimo), 20)
