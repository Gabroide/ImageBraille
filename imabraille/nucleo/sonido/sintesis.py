"""Audio de una gráfica: la altura sigue a y, y el sonido va de izquierda a derecha con x."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np

from imabraille.i18n import CASTELLANO
from imabraille.nucleo.funciones.estudio import evaluar
from imabraille.nucleo.funciones.lugares import TOLERANCIA, ClaseEvento, hallar_lugares
from imabraille.nucleo.funciones.modelo import Funcion, Grafica
from imabraille.nucleo.funciones.puntos import ClasePunto, cortes, puntos_notables
from imabraille.nucleo.funciones.resultados import Estudio
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.funciones.ventana import Ventana

from .opciones import VOLUMEN_MAX, OpcionesSonido

FRECUENCIA_MUESTREO = 22_050
PICO = 10 ** (-6 / 20)  # -6 dBFS
DURACION_PASO_S = 0.08
_RAMPA = round(0.005 * FRECUENCIA_MUESTREO)
_TREMOLO_HZ, _HONDURA_TREMOLO = 8, 0.7
_PARTE_TONOS = 0.5  # del pico; el resto queda para los eventos
# Armónicos y amplitud de cada función: senoidal, triangular y con impares más fuertes.
_TIMBRES = (
    ((1, 1.0),),
    ((1, 1.0), (3, -1 / 9), (5, 1 / 25)),
    ((1, 1.0), (3, 1 / 3), (5, 1 / 5)),
)


class SonidoEvento(Enum):
    """Sonidos breves del barrido."""

    CRUCE = "cruce del eje x"
    EXTREMO = "extremo relativo"
    DISCONTINUIDAD = "discontinuidad"


@dataclass(frozen=True)
class CurvaSonora:
    """Función con su timbre (0, 1 o 2), las x donde se interrumpe y los eventos de la ventana."""

    funcion: Funcion
    timbre: int
    interrupciones: tuple[float, ...]
    eventos: tuple[tuple[float, SonidoEvento], ...]


def preparar(
    modelo: Grafica, estudios: Sequence[Estudio], ventana: Ventana
) -> tuple[CurvaSonora, ...]:
    """Lo que hace falta de cada función de la gráfica para el barrido."""
    return tuple(
        CurvaSonora(
            c.funcion, i, tuple(cortes(e, ventana.x_min, ventana.x_max)),
            tuple(_eventos(c.funcion, e, ventana)))
        for i, (c, e) in enumerate(zip(modelo.curvas, estudios)))


def _eventos(
    funcion: Funcion, estudio: Estudio, ventana: Ventana
) -> list[tuple[float, SonidoEvento]]:
    hallados = []
    for p in puntos_notables(funcion, estudio, ventana.x_min, ventana.x_max):
        if ClasePunto.RAIZ in p.clases:
            hallados.append((p.x.aproximado, SonidoEvento.CRUCE))
        if ClasePunto.MAXIMO in p.clases or ClasePunto.MINIMO in p.clases:
            hallados.append((p.x.aproximado, SonidoEvento.EXTREMO))
    # Los mismos saltos que se anuncian en la exploración. Los textos no se usan.
    lugares = hallar_lugares(funcion, estudio, [], ventana, CASTELLANO, Escritura.SIGNOS)
    hallados += [
        (p.x, SonidoEvento.DISCONTINUIDAD) for p in lugares
        if any(e.clase is ClaseEvento.DISCONTINUIDAD for e in p.eventos)]
    return hallados


def barrido(
    curvas: Sequence[CurvaSonora], ventana: Ventana, opciones: OpcionesSonido
) -> np.ndarray:
    """Las curvas a la vez, de un lado a otro de la ventana: una fila por muestra y dos canales."""
    total = opciones.duracion_s * FRECUENCIA_MUESTREO
    xs = np.linspace(ventana.x_min, ventana.x_max, total)

    def muestra(x: float) -> int:
        return round((x - ventana.x_min) / (ventana.x_max - ventana.x_min) * (total - 1))

    tonos, eventos = np.zeros(total), np.zeros((total, 2))
    for curva in curvas:
        interrupciones = [muestra(x) for x in curva.interrupciones]
        tonos += _tono(evaluar(curva.funcion, xs), curva.timbre, ventana, opciones, interrupciones)
        for x, clase in curva.eventos if opciones.eventos else ():
            sonido = sonido_evento(clase)
            inicio = min(muestra(x), total - sonido.size)
            eventos[inicio:inicio + sonido.size] += _en_estereo(sonido, np.array([x]), ventana)
    audio = _PARTE_TONOS * _en_estereo(tonos / len(curvas), xs, ventana)
    audio += (1 - _PARTE_TONOS) * eventos
    # Solo se pasa si coinciden varios eventos.
    return _con_volumen(audio / max(1.0, np.abs(audio).max()), opciones)


def tono_paso(
    x: float, y: float | None, timbre: int, ventana: Ventana, opciones: OpcionesSonido
) -> np.ndarray:
    """Tono corto de un punto de la curva. En silencio si y es None, fuera del dominio."""
    ys = np.full(round(DURACION_PASO_S * FRECUENCIA_MUESTREO), np.nan if y is None else y)
    tono = _tono(ys, timbre, ventana, opciones)
    return _con_volumen(_PARTE_TONOS * _en_estereo(tono, np.array([x]), ventana), opciones)


def sonido_evento(clase: SonidoEvento) -> np.ndarray:
    """Un clic, una campana o dos clics, de -1 a 1 y en un solo canal."""
    if clase is SonidoEvento.EXTREMO:
        t = np.arange(round(0.06 * FRECUENCIA_MUESTREO)) / FRECUENCIA_MUESTREO
        # El segundo parcial no es armónico: suena a metal.
        onda = 0.7 * np.sin(2 * np.pi * 2000 * t) + 0.3 * np.sin(2 * np.pi * 5400 * t)
        return onda * np.exp(-t / 0.02) * _envolvente(np.ones(t.size, dtype=bool))
    t = np.arange(round(0.01 * FRECUENCIA_MUESTREO)) / FRECUENCIA_MUESTREO
    clic = np.sin(2 * np.pi * 1000 * t) * np.exp(-t / 0.005)
    if clase is SonidoEvento.CRUCE:
        return clic
    return np.concatenate([clic, np.zeros(round(0.05 * FRECUENCIA_MUESTREO)), clic])


def _tono(
    ys: np.ndarray, timbre: int, ventana: Ventana, opciones: OpcionesSonido,
    interrupciones: Iterable[int] = (),
) -> np.ndarray:
    """Tono de -1 a 1 que sigue a `ys`, con la fase continua. En silencio donde hay NaN."""
    suena = ~np.isnan(ys)
    altura = np.where(suena, (ys - ventana.y_min) / (ventana.y_max - ventana.y_min), 0.0)
    fuera = (altura < -TOLERANCIA) | (altura > 1 + TOLERANCIA)
    # Lineal en semitonos.
    intervalo = opciones.agudo_hz / opciones.grave_hz
    frecuencia = opciones.grave_hz * intervalo ** np.clip(altura, 0, 1)
    fase = 2 * np.pi * np.cumsum(frecuencia) / FRECUENCIA_MUESTREO
    armonicos = _TIMBRES[timbre]
    onda = sum(a * np.sin(n * fase) for n, a in armonicos) / sum(abs(a) for _, a in armonicos)
    t = np.arange(ys.size) / FRECUENCIA_MUESTREO
    tremolo = _HONDURA_TREMOLO * (0.5 - 0.5 * np.cos(2 * np.pi * _TREMOLO_HZ * t))
    return onda * _envolvente(suena, interrupciones) * (1 - tremolo * _envolvente(fuera))


def _envolvente(activo: np.ndarray, interrupciones: Iterable[int] = ()) -> np.ndarray:
    """1 donde está activo y 0 donde no, con una rampa al principio y al final de cada parte."""
    cambios = np.flatnonzero(np.diff(activo)) + 1
    limites = sorted({0, activo.size, *cambios.tolist(), *interrupciones})
    envolvente = np.zeros(activo.size)
    for i, j in zip(limites, limites[1:]):
        if activo[i]:
            subida = np.arange(j - i)
            envolvente[i:j] = np.minimum(1, np.minimum(subida, subida[::-1]) / _RAMPA)
    return envolvente


def _en_estereo(onda: np.ndarray, xs: np.ndarray, ventana: Ventana) -> np.ndarray:
    """Reparte la onda entre izquierda y derecha según x, con la potencia constante."""
    angulo = (xs - ventana.x_min) / (ventana.x_max - ventana.x_min) * np.pi / 2
    return np.column_stack([onda * np.cos(angulo), onda * np.sin(angulo)])


def _con_volumen(audio: np.ndarray, opciones: OpcionesSonido) -> np.ndarray:
    return audio * (PICO * opciones.volumen_pct / VOLUMEN_MAX)
