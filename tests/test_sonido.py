"""Sonido de las gráficas, sin reproducirlo: frecuencia, panorama, silencios, volumen y WAV."""

import io
import json
import wave
from functools import cache
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.configuracion import (
    Configuracion, cargar_configuracion, guardar_configuracion,
)
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica
from imabraille.nucleo.funciones.ventana import Ventana
from imabraille.nucleo.sonido.opciones import OpcionesSonido
from imabraille.nucleo.sonido.sintesis import (
    DURACION_PASO_S, FRECUENCIA_MUESTREO, PICO, CurvaSonora, SonidoEvento, barrido, preparar,
    sonido_evento, tono_paso,
)
from imabraille.nucleo.sonido.wav import a_wav
from imabraille.orden_grafica import leer_tramo

VENTANA = Ventana(-5.0, 5.0, -5.0, 5.0, 1.0, 1.0)
MUDO = OpcionesSonido(eventos=False)


@cache
def curvas(*expresiones: str) -> tuple[CurvaSonora, ...]:
    """Los tramos de cada función, separados por una barra."""
    modelo = Grafica.de(*(
        Funcion(tuple(leer_tramo(t) for t in e.split("|"))) for e in expresiones))
    return preparar(modelo, [estudiar(c.funcion) for c in modelo.curvas], VENTANA)


def parte(audio: np.ndarray, desde: float, hasta: float) -> np.ndarray:
    """Muestras entre dos x de la ventana."""
    i, j = (round((x + 5) / 10 * len(audio)) for x in (desde, hasta))
    return audio[i:j]


def frecuencia(audio: np.ndarray) -> float:
    """La más fuerte, con la FFT."""
    onda = audio.sum(axis=1) * np.hanning(len(audio))
    return float(np.argmax(np.abs(np.fft.rfft(onda, 8 * FRECUENCIA_MUESTREO)))) / 8


# Altura.
@pytest.mark.parametrize("expresion, esperada", [("-5", 220), ("0", 440), ("5", 880)])
def test_frecuencia_segun_y(expresion: str, esperada: float) -> None:
    audio = barrido(curvas(expresion), VENTANA, MUDO)
    assert frecuencia(parte(audio, -1, 1)) == pytest.approx(esperada, abs=1)


def test_la_altura_sube_con_la_recta() -> None:
    audio = barrido(curvas("x"), VENTANA, OpcionesSonido(duracion_s=20, eventos=False))
    assert frecuencia(parte(audio, -5, -4.95)) == pytest.approx(220, rel=0.03)
    assert frecuencia(parte(audio, 4.95, 5)) == pytest.approx(880, rel=0.03)


def test_rango_de_frecuencias_elegido() -> None:
    opciones = OpcionesSonido(grave_hz=300, agudo_hz=1200)
    for y, esperada in ((-5.0, 300), (5.0, 1200)):
        assert frecuencia(tono_paso(0, y, 0, VENTANA, opciones)) == pytest.approx(esperada, abs=5)


def test_fase_continua() -> None:
    audio = barrido(curvas("4*sen(x)"), VENTANA, MUDO)
    # Lo más que puede cambiar una senoide de 880 Hz entre dos muestras.
    maximo = PICO / 2 * 2 * np.pi * 880 / FRECUENCIA_MUESTREO
    assert np.abs(np.diff(audio, axis=0)).max() <= maximo


# Panorama.
def test_de_izquierda_a_derecha() -> None:
    audio = barrido(curvas("0"), VENTANA, MUDO)
    inicio, centro, final = (
        np.abs(parte(audio, *r)).max(axis=0) for r in ((-5, -4.8), (-0.1, 0.1), (4.8, 5)))
    assert inicio[0] > 20 * inicio[1]
    assert centro[0] == pytest.approx(centro[1], rel=0.05)
    assert final[1] > 20 * final[0]
    potencias = [np.square(m).sum() for m in (inicio, centro, final)]
    assert max(potencias) == pytest.approx(min(potencias), rel=0.1)


# Silencio e interrupciones.
def test_silencio_fuera_del_dominio() -> None:
    audio = barrido(curvas("raiz(x)"), VENTANA, OpcionesSonido())
    assert not parte(audio, -5, -0.01).any()
    assert parte(audio, 0.1, 5).any()
    assert not tono_paso(-1, None, 0, VENTANA, OpcionesSonido()).any()


def test_rampas_al_empezar_al_terminar_y_en_un_salto() -> None:
    audio = np.abs(barrido(curvas("-3 si x < 0|3 si x >= 0"), VENTANA, MUDO)).max(axis=1)
    medio = len(audio) // 2
    for i in (0, len(audio) - 1, medio):
        assert audio[max(i - 2, 0):i + 3].max() < 0.02
    assert audio[medio + 150:medio + 300].max() > 0.1


def test_tremolo_fuera_de_la_ventana() -> None:
    def minimo(onda: np.ndarray) -> float:
        """Menor fuerza de cada 10 ms, respecto a la mayor."""
        fuerza = np.abs(onda[:len(onda) // 220 * 220]).max(axis=1).reshape(-1, 220).max(axis=1)
        return fuerza.min() / fuerza.max()

    fuera, dentro = (
        parte(barrido(curvas(e), VENTANA, MUDO), -1, 1) for e in ("9", "5"))
    assert frecuencia(fuera) == pytest.approx(880, abs=1)
    assert minimo(fuera) < 0.5 < minimo(dentro)


# Eventos.
def test_eventos_de_cada_funcion() -> None:
    assert curvas("x^2-4")[0].eventos == (
        (-2.0, SonidoEvento.CRUCE), (0.0, SonidoEvento.EXTREMO), (2.0, SonidoEvento.CRUCE))
    assert curvas("1/x")[0].eventos == ((0.0, SonidoEvento.DISCONTINUIDAD),)
    seno = [clase for _, clase in curvas("sen(x)")[0].eventos]
    assert seno.count(SonidoEvento.CRUCE) == 3 and seno.count(SonidoEvento.EXTREMO) == 4
    assert curvas("sen(x)")[0].interrupciones == ()


def test_los_eventos_suenan_en_su_sitio_y_se_pueden_quitar() -> None:
    con, sin = (
        barrido(curvas("x^2-4"), VENTANA, OpcionesSonido(eventos=e)) for e in (True, False))
    distinto = np.abs(con - sin).max(axis=1)
    for x in (-2, 0, 2):
        assert parte(distinto, x, x + 0.1).max() > 0.1
    assert parte(distinto, -1.8, -0.1).max() < 1e-9


def test_sonidos_de_evento_distintos() -> None:
    clic, campana, doble = (sonido_evento(c) for c in SonidoEvento)
    assert campana.size == round(0.06 * FRECUENCIA_MUESTREO)
    assert clic.size < campana.size < doble.size
    assert np.array_equal(doble[:clic.size], clic) and np.array_equal(doble[-clic.size:], clic)


# Volumen.
@pytest.mark.parametrize("expresiones", [
    ("x^2-4",), ("tan(x)",), ("sen(40*x)",), ("x", "x^2-4", "sen(x)"),
])
def test_nunca_pasa_de_menos_6_dbfs(expresiones: tuple[str, ...]) -> None:
    pico = np.abs(barrido(curvas(*expresiones), VENTANA, OpcionesSonido())).max()
    assert 0.1 < pico <= 10 ** (-6 / 20) + 1e-12


def test_volumen_elegido() -> None:
    fuerte, flojo = (
        barrido(curvas("x^2-4"), VENTANA, OpcionesSonido(volumen_pct=v)) for v in (100, 50))
    assert np.allclose(flojo, fuerte / 2)


def test_un_timbre_para_cada_funcion() -> None:
    tonos = [tono_paso(0, 0, i, VENTANA, MUDO) for i in range(3)]
    assert all(frecuencia(t) == pytest.approx(440, abs=5) for t in tonos)
    assert not any(np.allclose(tonos[i], tonos[j]) for i, j in ((0, 1), (0, 2), (1, 2)))


def test_tono_de_un_paso() -> None:
    tono = tono_paso(-5, 5, 0, VENTANA, OpcionesSonido())
    assert len(tono) == round(DURACION_PASO_S * FRECUENCIA_MUESTREO)
    assert tono[:, 0].any() and not tono[:, 1].any()
    assert np.abs(tono).max() <= PICO


# WAV y opciones.
@pytest.mark.parametrize("segundos", [2, 7])
def test_wav(segundos: int) -> None:
    audio = barrido(curvas("x^2-4"), VENTANA, OpcionesSonido(duracion_s=segundos))
    with wave.open(io.BytesIO(a_wav(audio))) as archivo:
        assert archivo.getnframes() / archivo.getframerate() == segundos
        assert (archivo.getframerate(), archivo.getnchannels(), archivo.getsampwidth()) == (
            22_050, 2, 2)
        leido = np.frombuffer(archivo.readframes(archivo.getnframes()), "<i2").reshape(-1, 2)
    assert np.allclose(leido / 32767, audio, atol=1 / 32767)


@pytest.mark.parametrize("opcion", [
    {"duracion_s": 1}, {"duracion_s": 21}, {"grave_hz": 50}, {"agudo_hz": 5000}, {"volumen_pct": 0},
])
def test_opciones_no_validas(opcion: dict[str, int]) -> None:
    with pytest.raises(ValueError, match="debe estar entre"):
        OpcionesSonido(**opcion)


def test_configuracion_con_sonido_y_antigua(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(sonido=OpcionesSonido(duracion_s=8, pasos=False))
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["sonido"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()
