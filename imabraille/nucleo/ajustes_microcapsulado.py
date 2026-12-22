"""Ajustes del PDF para papel microcapsulado que se recuerdan entre usos."""

from dataclasses import dataclass
from enum import Enum

from imabraille.i18n import M_, N_

GROSOR_MIN_MM, GROSOR_MAX_MM = 0.5, 2.0


class ModoRotulos(Enum):
    """Dónde se escribe el texto de los rótulos de una imagen."""

    DENTRO = N_("En braille, dentro del gráfico")
    LEYENDA = N_("En una leyenda aparte, con claves en el gráfico")


@dataclass(frozen=True)
class AjustesMicrocapsulado:
    """`tinta` añade los textos en gris muy claro, que puede hincharse algo."""

    grosor_mm: float = 1.0
    rotulos: ModoRotulos = ModoRotulos.DENTRO
    tinta: bool = False

    def __post_init__(self) -> None:
        if not GROSOR_MIN_MM <= self.grosor_mm <= GROSOR_MAX_MM:
            raise ValueError(M_(
                "El grosor de las líneas debe estar entre {minimo} y {maximo} mm.",
                minimo=f"{GROSOR_MIN_MM:.1f}".replace(".", ","),
                maximo=f"{GROSOR_MAX_MM:.1f}".replace(".", ",")))
