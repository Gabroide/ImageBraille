"""Cancelación de cálculos largos: se comprueba una bandera cada poco."""

from collections.abc import Callable

# Se llama a menudo durante el cálculo. Lanza `Cancelado` si hay que dejarlo.
Comprobar = Callable[[], None]


class Cancelado(Exception):
    """El usuario ha cancelado el cálculo."""


def seguir() -> None:
    """Comprobación de los cálculos que no se pueden cancelar."""


def comprobar_bandera(cancelado: Callable[[], bool]) -> Comprobar:
    """Comprobación que lanza `Cancelado` cuando la bandera vale True."""

    def comprobar() -> None:
        if cancelado():
            raise Cancelado

    return comprobar
