"""Recorrido de una gráfica paso a paso, con el texto que se anuncia en cada movimiento."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from imabraille.i18n import CASTELLANO, M_, N_, Contenido

from .cortes import puntos_de_corte
from .definicion import escribir_decimal
from .descripcion import describir_decimal
from .expresiones import leer_numero
from .grafica import GraficaTactil
from .informe import redactar
from .lugares import (
    AL_LADO, TOLERANCIA, ClaseEvento, Evento, Lugar, hallar_lugares, monotonia_en, valor_en_x,
)
from .numeros import escribir_aproximado, valor_exacto
from .resultados import Estudio, Monotonia
from .textos import Escritura, texto

MAX_PASOS = 10_000  # los que caben en la ventana con el paso más corto
_DECIMALES = 3
_GRANDE = 1e12
_MONOTONIA = {
    Monotonia.CRECIENTE: "rec_creciente", Monotonia.DECRECIENTE: "rec_decreciente",
    Monotonia.CONSTANTE: "rec_constante",
}
_RESUMEN = ("ap_funcion", "ap_dominio", "ap_cortes", "ap_monotonia", "ap_asintotas")


class TipoPaso(Enum):
    """Cuánto avanza x en cada movimiento."""

    DECIMA = N_("una décima de marca")
    MARCA = N_("una marca entera")
    OTRO = N_("otro valor")


@dataclass(frozen=True)
class Anuncio:
    """Texto que se lee y eventos atravesados, en el orden del movimiento."""

    texto: str
    eventos: tuple[Evento, ...] = ()


class RecorridoGrafica:
    """Función activa, x actual y paso. Empieza en el extremo izquierdo de la ventana.

    Los pasos van a los múltiplos del paso, también desde un punto notable que esté entre dos.
    """

    def __init__(
        self, grafica: GraficaTactil, estudios: Sequence[Estudio],
        idioma: Contenido = CASTELLANO, escritura: Escritura = Escritura.PALABRAS,
    ) -> None:
        self._curvas, self._estudios = grafica.modelo.curvas, estudios
        self._ventana, self._escala = grafica.escala.ventana, grafica.escala
        self._idioma, self._escritura = idioma, escritura
        self._ancho = self._ventana.x_max - self._ventana.x_min
        self.activa = 0
        self.x = self._ventana.x_min
        self.paso = self._ventana.paso_x / 10
        cortes = puntos_de_corte(grafica.cortes)
        self._lugares = [
            hallar_lugares(
                c.funcion, e, [p for p in cortes if c.clave in p.claves], self._ventana, idioma,
                escritura)
            for c, e in zip(self._curvas, estudios)
        ]

    # Movimientos.
    def avanzar(self) -> Anuncio:
        """Al siguiente múltiplo del paso."""
        return self._dar_paso(1)

    def retroceder(self) -> Anuncio:
        """Al múltiplo del paso anterior."""
        return self._dar_paso(-1)

    def siguiente_notable(self) -> Anuncio:
        """Al primer punto notable, unión, discontinuidad o extremo del dominio a la derecha."""
        return self._saltar(1)

    def anterior_notable(self) -> Anuncio:
        """Como `siguiente_notable`, hacia la izquierda."""
        return self._saltar(-1)

    def ir_al_inicio(self) -> Anuncio:
        """Al extremo izquierdo de la ventana."""
        return self._ir(self._ventana.x_min, self._t("rec_principio"))

    def ir_al_final(self) -> Anuncio:
        """Al extremo derecho de la ventana."""
        return self._ir(self._ventana.x_max, self._t("rec_final"))

    def cambiar_funcion(self, sentido: int) -> Anuncio:
        """A la función siguiente (1) o anterior (-1), en la misma x. Tras la última, la primera."""
        if len(self._curvas) == 1:
            return self._ir(self.x, self._t("rec_una_funcion"))
        self.activa = (self.activa + sentido) % len(self._curvas)
        curva = self._curvas[self.activa]
        estilo = self._t(f"{curva.estilo.value}_estilo")
        return self._ir(
            self.x, self._t("funcion_varias", funcion=curva.clave, estilo=estilo))

    def anunciar(self) -> Anuncio:
        """El punto actual, sin moverse."""
        return self._ir(self.x)

    def resumen(self) -> str:
        """Lo principal del estudio de la función activa."""
        secciones = redactar(
            self._curvas[self.activa].funcion, self._estudios[self.activa], self._idioma,
            self._escritura)
        titulos = {self._t(clave) for clave in _RESUMEN}
        return " ".join(f for s in secciones if s.titulo in titulos for f in s.frases)

    def poner_paso(self, tipo: TipoPaso, escrito: str = "") -> str:
        """Cambia el paso y devuelve el anuncio. `escrito` es el valor si el tipo es `OTRO`.

        Lanza `ValueError` si no es un número o no sirve para recorrer la ventana.
        """
        marca = self._ventana.paso_x
        if tipo is TipoPaso.OTRO:
            paso = valor_exacto(leer_numero(escrito)).aproximado
            if not self._ancho / MAX_PASOS <= paso <= self._ancho:
                menor, mayor = (
                    escribir_decimal(n) for n in (self._ancho / MAX_PASOS, self._ancho))
                raise ValueError(
                    M_("El paso debe estar entre {menor} y {mayor}.", menor=menor, mayor=mayor))
        else:
            paso = marca / 10 if tipo is TipoPaso.DECIMA else marca
        self.paso = paso
        return self._t("rec_paso", paso=self._n(paso, paso)) + "."

    @property
    def valor(self) -> float | None:
        """y en la x actual, o None fuera del dominio."""
        return self._valor(self.x)

    @property
    def punto(self) -> tuple[float, float]:
        """Dónde poner el cursor: la curva o, si no se ve ahí, lo más cerca posible.

        Fuera del dominio, sobre el eje x.
        """
        y, v = self._valor(self.x), self._ventana
        return self.x, self._escala.y_del_eje_x if y is None else min(max(y, v.y_min), v.y_max)

    # Cómo se mueve.
    def _dar_paso(self, sentido: int) -> Anuncio:
        v, holgura = self._ventana, self._ancho * TOLERANCIA / self.paso
        if sentido > 0:
            multiplo = math.floor(self.x / self.paso + holgura) + 1
        else:
            multiplo = math.ceil(self.x / self.paso - holgura) - 1
        # Sin el ruido del producto: 3 por 0,1 debe ser 0,3.
        destino = float(f"{multiplo * self.paso:.12g}")
        destino = min(max(destino, v.x_min), v.x_max)
        if self._misma(destino, self.x):
            return self._ir(self.x, self._t("rec_final" if sentido > 0 else "rec_principio"))
        desde, hasta = sorted((self.x, destino))
        pasados = [
            p for p in self._lugares[self.activa]
            if desde < p.x < hasta and not self._misma(p.x, desde) and not self._misma(p.x, hasta)
        ][::sentido]
        anuncio = self._ir(destino)
        frases = [*(f"{self._escribir(p)}." for p in pasados), anuncio.texto]
        eventos = tuple(e for p in pasados for e in p.eventos) + anuncio.eventos
        return Anuncio(" ".join(frases), eventos)

    def _saltar(self, sentido: int) -> Anuncio:
        lugares = self._lugares[self.activa][::sentido]
        for p in lugares:
            if (p.x - self.x) * sentido > 0 and not self._misma(p.x, self.x):
                return self._ir(p.x)
        return self._ir(
            self.x, self._t("rec_sin_siguiente" if sentido > 0 else "rec_sin_anterior"))

    def _ir(self, x: float, aviso: str = "") -> Anuncio:
        """Pone x y lo anuncia. Si hay un lugar en ella, se queda en su valor exacto."""
        lugar = self._lugar(x) or Lugar(x, self._valor(x), ())
        self.x = lugar.x
        texto_lugar = self._escribir(lugar)
        tendencia = None if lugar.y is None else self._tendencia(lugar)
        if tendencia is not None:
            texto_lugar += f"; {self._t(_MONOTONIA[tendencia])}"
        eventos = lugar.eventos
        if lugar.y is None:
            fuera = self._t("rec_fuera_dominio")
            eventos += (Evento(ClaseEvento.FUERA_DEL_DOMINIO, lugar.x, fuera),)
        return Anuncio((f"{aviso}. " if aviso else "") + f"{texto_lugar}.", eventos)

    # Qué hay en cada x.
    def _misma(self, x: float, otra: float) -> bool:
        return abs(x - otra) <= self._ancho * TOLERANCIA

    def _lugar(self, x: float) -> Lugar | None:
        return next((p for p in self._lugares[self.activa] if self._misma(p.x, x)), None)

    def _valor(self, x: float) -> float | None:
        lugar = self._lugar(x)
        if lugar is not None:
            return lugar.y
        return valor_en_x(self._curvas[self.activa].funcion, x)

    def _tendencia(self, lugar: Lugar) -> Monotonia | None:
        """Monotonía, si es la misma a los dos lados y la función no da un salto."""
        if any(e.clase is ClaseEvento.DISCONTINUIDAD for e in lugar.eventos):
            return None
        estudio, lado = self._estudios[self.activa], self._ancho * AL_LADO
        izquierda = monotonia_en(estudio, lugar.x - lado)
        derecha = monotonia_en(estudio, lugar.x + lado)
        return izquierda if izquierda is derecha else None

    # Textos.
    def _escribir(self, lugar: Lugar) -> str:
        """Nombres de los eventos y coordenadas."""
        partes = [f"x {self._n(lugar.x, self.paso)}"]
        if lugar.y is None:
            partes.append(self._t("rec_fuera_dominio"))
        else:
            v = self._ventana
            # Con un paso corto, y también cambia poco.
            detalle = v.paso_y * min(1.0, 10 * self.paso / v.paso_x)
            partes.append(f"y {self._n(lugar.y, detalle)}")
            margen = (v.y_max - v.y_min) * TOLERANCIA
            if not v.y_min - margen <= lugar.y <= v.y_max + margen:
                partes.append(self._t("rec_fuera_ventana"))
        coordenadas = "; ".join(partes)
        if not lugar.eventos:
            return coordenadas
        solo_notables = all(e.clase is ClaseEvento.NOTABLE for e in lugar.eventos)
        nombres = ". ".join(e.texto for e in lugar.eventos)
        return f"{nombres}{', ' if solo_notables else '. '}{coordenadas}"

    def _t(self, clave: str, **datos: object) -> str:
        return texto(clave, self._idioma, self._escritura, **datos)

    def _n(self, numero: float, detalle: float) -> str:
        """Con las cifras necesarias para distinguir dos números separados por `detalle`."""
        if abs(numero) < 1e-9 * detalle:
            numero = 0.0
        decimales = 2 - math.floor(math.log10(detalle))
        con_signos = self._escritura is Escritura.SIGNOS
        if decimales <= _DECIMALES or abs(numero) >= _GRANDE:
            if con_signos:
                return escribir_aproximado(numero)
            return describir_decimal(numero, self._idioma)
        escrito = escribir_decimal(round(abs(numero), decimales))
        menos = "-" if con_signos else f"{self._t('menos')} "
        return f"{menos}{escrito}" if numero < 0 and escrito != "0" else escrito
