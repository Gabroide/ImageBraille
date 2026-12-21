"""Ajustes de la copia en tinta que se recuerdan entre usos."""

from dataclasses import dataclass, field
from enum import Enum

from imabraille.i18n import M_, N_

DESPLAZAMIENTO_MAX_MM = 100.0


class ModoTinta(Enum):
    """Tamaño de las páginas del PDF."""

    A4 = N_("Ajustado a A4")
    REAL = N_("Tamaño real, para superponer (1:1)")


@dataclass(frozen=True)
class Calibracion:
    """Distancia medida desde los bordes del papel hasta el centro del primer punto."""

    izquierda_mm: float
    arriba_mm: float

    def __post_init__(self) -> None:
        if not all(0 <= mm <= DESPLAZAMIENTO_MAX_MM for mm in (self.izquierda_mm, self.arriba_mm)):
            raise ValueError(
                M_("Las distancias de la calibración deben estar entre 0 y {maximo:g} mm.",
                   maximo=DESPLAZAMIENTO_MAX_MM))


@dataclass(frozen=True)
class AjustesTinta:
    """`calibraciones`, por clave de modelo de impresora; solo se usan a tamaño real."""

    modo: ModoTinta = ModoTinta.A4
    espejo: bool = False
    imagen: bool = True
    calibraciones: dict[str, Calibracion] = field(default_factory=dict)

    def calibracion(self, modelo: str) -> Calibracion | None:
        """La medida en ese modelo, o None si no se ha medido."""
        return self.calibraciones.get(modelo)

    def con_calibracion(self, modelo: str, calibracion: Calibracion | None) -> "AjustesTinta":
        """Copia con la medida de ese modelo cambiada (None la borra)."""
        calibraciones = {clave: c for clave, c in self.calibraciones.items() if clave != modelo}
        if calibracion is not None:
            calibraciones[modelo] = calibracion
        return AjustesTinta(self.modo, self.espejo, self.imagen, calibraciones)
