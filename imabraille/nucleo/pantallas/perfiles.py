"""Dispositivos: los datos están en `perfiles.json`, para añadir modelos sin tocar el código."""

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from imabraille.i18n import M_, N_, Mensaje, unir
from imabraille.nucleo.pagina import HOLGURA_MALLA, Pagina

_ARCHIVO = Path(__file__).with_name("perfiles.json")
# Datos que pueden estar sin confirmar, como se nombran en el aviso.
_DATOS = {
    "columnas": N_("el número de columnas de pines"),
    "filas": N_("el número de filas de pines"),
    "separacion_mm": N_("la distancia entre pines"),
    "celdas_braille": N_("las celdas braille aparte"),
    "formatos": N_("cómo muestra los archivos exportados"),
}


class FormatoPantalla(Enum):
    """Archivos que abre un dispositivo."""

    PNG = "png"
    EBRAILLE = "ebraille"


@dataclass(frozen=True)
class PaginaPantalla(Pagina):
    """Superficie de pines, como si fuera un papel sin márgenes ni los límites de la impresora."""

    def _comprobar_papel(self) -> None:
        """No es un papel de verdad."""

    def _comprobar_distancia(self) -> None:
        """Es la del dispositivo."""


@dataclass(frozen=True)
class PerfilPantalla:
    """Un dispositivo. `sin_confirmar` son los campos que no ha confirmado el fabricante.

    `celdas_braille` es la zona de texto aparte de los pines, o 0 si no la hay.
    """

    nombre: str
    columnas: int
    filas: int
    separacion_mm: float
    celdas_braille: int = 0
    formatos: tuple[FormatoPantalla, ...] = (FormatoPantalla.PNG,)
    sin_confirmar: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.columnas % 2 or self.filas % 4:
            raise ValueError(M_(
                "{dispositivo}: las columnas de pines deben ser pares y las filas, múltiplo de 4.",
                dispositivo=self.nombre))

    @property
    def pagina(self) -> PaginaPantalla:
        """La página cuya malla tiene un punto por pin."""
        holgura = HOLGURA_MALLA / 100
        return PaginaPantalla(
            self.columnas * self.separacion_mm + holgura, self.filas * self.separacion_mm + holgura,
            self.separacion_mm, 0, 0, 0, 0)

    @property
    def avisos(self) -> tuple[Mensaje, ...]:
        """Lo que hay que comprobar en el aparato."""
        if not self.sin_confirmar:
            return ()
        return (M_(
            "{dispositivo}: el fabricante no ha confirmado {datos}. Compruebe el resultado en el "
            "aparato.", dispositivo=self.nombre,
            datos=unir((M_(_DATOS[campo]) for campo in self.sin_confirmar), "; ")),)


def cargar_perfiles(ruta: Path = _ARCHIVO) -> dict[str, PerfilPantalla]:
    """Los dispositivos del archivo, por su clave."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {
        clave: PerfilPantalla(**{
            **campos, "formatos": tuple(map(FormatoPantalla, campos["formatos"])),
            "sin_confirmar": tuple(campos["sin_confirmar"])})
        for clave, campos in datos.items()}


PERFILES = cargar_perfiles()
