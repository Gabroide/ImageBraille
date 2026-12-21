"""Opciones del sonido de las gráficas."""

from dataclasses import dataclass

from imabraille.i18n import M_

DURACION_MIN, DURACION_MAX = 2, 20
GRAVE_MIN, GRAVE_MAX = 100, 500
AGUDO_MIN, AGUDO_MAX = 600, 2000
VOLUMEN_MIN, VOLUMEN_MAX = 10, 100


@dataclass(frozen=True)
class OpcionesSonido:
    """`grave_hz` suena en la y mínima de la ventana y `agudo_hz`, en la máxima."""

    duracion_s: int = 4
    grave_hz: int = 220
    agudo_hz: int = 880
    volumen_pct: int = 100
    eventos: bool = True
    pasos: bool = True  # un tono en cada paso de la exploración

    def __post_init__(self) -> None:
        for nombre, valor, minimo, maximo in (
            (M_("La duración del barrido"), self.duracion_s, DURACION_MIN, DURACION_MAX),
            (M_("La frecuencia más grave"), self.grave_hz, GRAVE_MIN, GRAVE_MAX),
            (M_("La frecuencia más aguda"), self.agudo_hz, AGUDO_MIN, AGUDO_MAX),
            (M_("El volumen"), self.volumen_pct, VOLUMEN_MIN, VOLUMEN_MAX),
        ):
            if not minimo <= valor <= maximo:
                raise ValueError(M_(
                    "{nombre} debe estar entre {minimo} y {maximo}.",
                    nombre=nombre, minimo=minimo, maximo=maximo))
