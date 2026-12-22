"""Deshacer, en su orden, las propuestas que cambian opciones y no solo puntos."""

from collections.abc import Callable
from dataclasses import dataclass, field

from imabraille.nucleo.edicion import CapaEdicion


@dataclass
class HistorialPropuestas:
    """Se intercala con los pasos de la edición: cada propuesta recuerda el último que había."""

    _pasos: list[tuple[object | None, Callable[[], None]]] = field(default_factory=list)

    def anotar(self, edicion: CapaEdicion, deshacer: Callable[[], None]) -> None:
        """Apunta una propuesta ya aplicada. `edicion` es la que queda en uso tras aplicarla."""
        self._pasos.append((edicion.ultimo_paso, deshacer))

    def deshacer(self, edicion: CapaEdicion) -> bool:
        """Deshace la última propuesta. False si antes hay que deshacer algo de la edición."""
        if not self._pasos:
            return False
        anterior, deshacer = self._pasos[-1]
        # Sin pasos, la edición ya no recuerda los más antiguos.
        if edicion.puede_deshacer and edicion.ultimo_paso is not anterior:
            return False
        self._pasos.pop()
        deshacer()
        return True
