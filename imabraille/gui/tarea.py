"""Cálculo en segundo plano: agrupa cambios seguidos y descarta resultados antiguos."""

import threading
from collections.abc import Callable
from typing import Any

# Segundos que se espera tras el último cambio antes de calcular.
ESPERA_S = 0.3


class Tarea:
    """Ejecuta `funcion` en un hilo tras `espera` segundos sin nuevas peticiones.

    Solo llega a `al_terminar` el resultado de la última petición; los de
    peticiones anteriores se descartan. Los cálculos no se solapan. Los avisos
    se entregan con `llamar_en_gui` (en la ventana, `wx.CallAfter`).
    """

    def __init__(
        self,
        funcion: Callable[..., Any],
        al_empezar: Callable[[], None],
        al_terminar: Callable[[Any], None],
        al_fallar: Callable[[Exception], None],
        llamar_en_gui: Callable[..., None],
        espera: float = ESPERA_S,
    ) -> None:
        self._funcion = funcion
        self._al_empezar = al_empezar
        self._al_terminar = al_terminar
        self._al_fallar = al_fallar
        self._llamar = llamar_en_gui
        self._espera = espera
        self._generacion = 0
        self._temporizador: threading.Timer | None = None
        self._cerrojo = threading.Lock()
        self._calculo = threading.Lock()

    def pedir(self, *argumentos: Any) -> None:
        """Pide un cálculo nuevo; anula el que estuviera esperando."""
        with self._cerrojo:
            self._generacion += 1
            if self._temporizador is not None:
                self._temporizador.cancel()
            self._temporizador = threading.Timer(
                self._espera, self._ejecutar, (self._generacion, argumentos)
            )
            self._temporizador.daemon = True
            self._temporizador.start()

    def cancelar(self) -> None:
        """Descarta lo pendiente y lo que esté en curso."""
        with self._cerrojo:
            self._generacion += 1
            if self._temporizador is not None:
                self._temporizador.cancel()

    def _vigente(self, generacion: int) -> bool:
        with self._cerrojo:
            return generacion == self._generacion

    def _ejecutar(self, generacion: int, argumentos: tuple[Any, ...]) -> None:
        with self._calculo:
            if not self._vigente(generacion):
                return
            self._llamar(self._al_empezar)
            try:
                resultado = self._funcion(*argumentos)
            except Exception as error:  # noqa: BLE001 - se muestra al usuario
                if self._vigente(generacion):
                    self._llamar(self._al_fallar, error)
                return
            self._llamar(self._entregar, generacion, resultado)

    def _entregar(self, generacion: int, resultado: Any) -> None:
        # Se comprueba otra vez al entregar: pudo llegar otra petición mientras tanto.
        if self._vigente(generacion):
            self._al_terminar(resultado)
