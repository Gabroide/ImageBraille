"""Qué aparatos tienen conexión directa."""

from collections.abc import Callable

from .dot_pad import DotPad
from .modelo import Avisar, ControladorPantalla

# Por la clave de su perfil. Al crearlo puede lanzar `ErrorPantalla`.
CONTROLADORES: dict[str, Callable[[Avisar], ControladorPantalla]] = {"dot_pad_320": DotPad}
