"""Lo que tiene en común la conexión con cualquier pantalla táctil."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

from imabraille.i18n import N_
from imabraille.nucleo.malla import MallaPuntos


class ErrorPantalla(Exception):
    """No se puede usar el aparato."""


class Conexion(Enum):
    """Por dónde se llega al aparato."""

    USB = N_("cable USB")
    BLUETOOTH = N_("Bluetooth")


@dataclass(frozen=True)
class Aparato:
    """Uno encontrado al buscar: su puerto COM o su nombre Bluetooth."""

    nombre: str
    conexion: Conexion


class Suceso(Enum):
    """Cambios de la conexión."""

    CONECTADO = auto()
    DESCONECTADO = auto()


class Boton(Enum):
    """Órdenes que se pueden dar con los botones del aparato."""

    IZQUIERDA = auto()
    DERECHA = auto()
    ARRIBA = auto()
    ABAJO = auto()
    ACERCAR = auto()
    ALEJAR = auto()


# Los avisos pueden llegar desde cualquier hilo.
Avisar = Callable[[Aparato | Suceso | Boton], None]


class ControladorPantalla(Protocol):
    """Conexión con un aparato. Avisa de los que encuentra, de sus cambios y de sus botones."""

    @property
    def conectado(self) -> bool:
        """Si se le pueden enviar dibujos."""

    def buscar(self) -> None:
        """Empieza a buscar aparatos, sin esperar a encontrarlos."""

    def parar_busqueda(self) -> None:
        """Deja de buscar."""

    def conectar(self, aparato: Aparato) -> None:
        """Pide la conexión. Está hecha cuando llega `Suceso.CONECTADO`."""

    def desconectar(self) -> None:
        """Cierra la conexión o deja de intentarla."""

    def enviar(self, malla: MallaPuntos) -> None:
        """Levanta los pines de la malla y baja los demás. Lanza `ErrorPantalla`."""
