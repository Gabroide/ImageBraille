"""Varios interesados en los cambios de un mismo control."""

from collections.abc import Callable


class Observadores(list[Callable[[], None]]):
    """Al llamarla, llama a cada una de las funciones que tiene."""

    def __call__(self) -> None:
        for observador in tuple(self):  # alguno puede quitarse al recibir el aviso
            observador()
