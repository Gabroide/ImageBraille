"""Operaciones con límite de tiempo en un proceso aparte, que se puede cortar si no termina.

El proceso se reutiliza entre operaciones, porque importar sympy tarda. Su arranque no cuenta
para el límite. En el ejecutable necesita `multiprocessing.freeze_support()` en `__main__.py`.
"""

import multiprocessing
from collections.abc import Callable
from importlib import import_module
from multiprocessing.connection import Connection
from threading import Lock
from typing import Any

from imabraille.i18n import M_

LIMITE_S = 3.0
ARRANQUE_S = 60.0


class TiempoAgotado(Exception):
    """La operación no ha terminado a tiempo."""


class OperacionFallida(Exception):
    """La operación ha terminado con un error."""


class Ejecutor:
    """Proceso auxiliar. Se puede usar desde varios hilos: las operaciones van de una en una.

    `modulo` se importa al arrancar, para que su carga no cuente en el límite.
    """

    def __init__(self, modulo: str) -> None:
        self._modulo = modulo
        self._cerrojo = Lock()
        self._proceso: Any = None
        self._canal: Connection | None = None
        self._listo = False

    def ejecutar(self, funcion: Callable[..., Any], *argumentos: Any,
                 limite: float | None = None) -> Any:
        """Resultado de `funcion`, que debe estar en el nivel superior de un módulo.

        Lanza `TiempoAgotado` u `OperacionFallida`. Sin `limite`, se aplica `LIMITE_S`.
        """
        with self._cerrojo:
            try:
                canal = self._preparar()
                canal.send((funcion, argumentos))
                if not canal.poll(LIMITE_S if limite is None else limite):
                    self._cerrar()
                    self._arrancar()  # así se adelanta la espera de la operación siguiente
                    raise TiempoAgotado
                correcto, resultado = canal.recv()
            except (OSError, EOFError) as error:
                self._cerrar()
                raise OperacionFallida(M_("El proceso auxiliar se ha cerrado")) from error
        if not correcto:
            raise OperacionFallida(resultado)
        return resultado

    def cerrar(self) -> None:
        """Termina el proceso. La operación siguiente arranca otro."""
        with self._cerrojo:
            self._cerrar()

    def _preparar(self) -> Connection:
        if self._proceso is None or not self._proceso.is_alive():
            self._cerrar()
            self._arrancar()
        assert self._canal is not None
        if not self._listo:
            if not self._canal.poll(ARRANQUE_S):
                raise OSError(M_("El proceso auxiliar no arranca"))
            self._canal.recv()
            self._listo = True
        return self._canal

    def _arrancar(self) -> None:
        contexto = multiprocessing.get_context("spawn")
        self._canal, extremo = contexto.Pipe()
        self._proceso = contexto.Process(target=_atender, args=(extremo, self._modulo), daemon=True)
        self._proceso.start()
        extremo.close()
        self._listo = False

    def _cerrar(self) -> None:
        if self._proceso is not None:
            self._proceso.kill()
            self._proceso.join()
        if self._canal is not None:
            self._canal.close()
        self._proceso = self._canal = None


def _atender(canal: Connection, modulo: str) -> None:
    """Bucle del proceso auxiliar, hasta que se cierre el otro extremo."""
    import_module(modulo)
    canal.send(None)
    while True:
        try:
            funcion, argumentos = canal.recv()
        except (EOFError, OSError):
            return
        try:
            respuesta = (True, funcion(*argumentos))
        except Exception as error:  # noqa: BLE001 - sympy lanza errores de muchos tipos
            respuesta = (False, f"{type(error).__name__}: {error}")
        try:
            canal.send(respuesta)
        except OSError:
            return
        except Exception as error:  # noqa: BLE001 - resultado que no se puede transmitir
            canal.send((False, f"{type(error).__name__}: {error}"))
