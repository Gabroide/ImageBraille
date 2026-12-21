"""Reproducción del sonido en un hilo, para no bloquear la interfaz."""

import math
import queue
import threading
import time
from collections.abc import Callable

import numpy as np
import wx

from imabraille.i18n import _
from imabraille.nucleo.sonido.opciones import OpcionesSonido
from imabraille.nucleo.sonido.sintesis import FRECUENCIA_MUESTREO

SIN_AUDIO = (
    _("No se puede reproducir el sonido: no hay ningún dispositivo de audio disponible. "
    "El barrido se puede exportar a WAV en el menú Sonido. "
    "Si conecta un dispositivo, reinicie el programa.")
)
_Pedido = tuple[Callable[[], np.ndarray], Callable[[], None]]


class Reproductor:
    """Un sonido cada vez: pedir otro corta el anterior. `opciones` vale para todas las gráficas."""

    def __init__(self) -> None:
        self.opciones = OpcionesSonido()
        self._pedidos: queue.SimpleQueue[_Pedido | None] = queue.SimpleQueue()
        self._hilo: threading.Thread | None = None
        self._hasta = 0.0

    @property
    def sonando(self) -> bool:
        """Si hay un sonido en marcha o a punto de empezar."""
        return time.monotonic() < self._hasta

    def reproducir(self, crear: Callable[[], np.ndarray], al_fallar: Callable[[], None]) -> None:
        """Sintetiza con `crear` y reproduce. Sin audio, llama a `al_fallar` desde la interfaz."""
        self._hasta = math.inf
        self._pedidos.put((crear, al_fallar))
        if self._hilo is None:
            self._hilo = threading.Thread(target=self._trabajar, daemon=True)
            self._hilo.start()

    def parar(self) -> None:
        """Corta el sonido, si lo hay."""
        if self.sonando:
            self._hasta = 0.0
            self._pedidos.put(None)

    def _trabajar(self) -> None:
        while True:
            pedido = self._pedidos.get()
            while not self._pedidos.empty():  # solo cuenta el último
                pedido = self._pedidos.get()
            try:
                self._atender(pedido)
            except Exception:  # noqa: BLE001 - PortAudio falla de muchas formas; se avisa al usuario
                self._hasta = 0.0
                if pedido is not None:
                    wx.CallAfter(pedido[1])

    def _atender(self, pedido: _Pedido | None) -> None:
        import sounddevice  # aquí: al importarse busca los dispositivos, y puede tardar o fallar

        if pedido is None:
            sounddevice.stop()
            self._hasta = 0.0
            return
        audio = pedido[0]()
        sounddevice.play(audio.astype(np.float32), FRECUENCIA_MUESTREO)
        self._hasta = time.monotonic() + len(audio) / FRECUENCIA_MUESTREO


reproductor = Reproductor()
