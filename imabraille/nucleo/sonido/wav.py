"""Archivo WAV de 16 bits a partir del audio sintetizado."""

import io
import wave

import numpy as np

from .sintesis import FRECUENCIA_MUESTREO


def a_wav(audio: np.ndarray) -> bytes:
    """Contenido del archivo. `audio` lleva una fila por muestra y una columna por canal, de -1 a 1."""
    destino = io.BytesIO()
    with wave.open(destino, "wb") as archivo:
        archivo.setnchannels(audio.shape[1])
        archivo.setsampwidth(2)
        archivo.setframerate(FRECUENCIA_MUESTREO)
        archivo.writeframes(np.rint(audio * 32767).astype("<i2").tobytes())
    return destino.getvalue()
