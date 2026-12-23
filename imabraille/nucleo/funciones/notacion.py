"""Notaciones braille de las fórmulas: en código matemático (CMU) o con palabras."""

from dataclasses import dataclass

from imabraille.nucleo.braille.matematicas import motor_disponible

from .textos import Escritura


@dataclass(frozen=True)
class Notacion:
    """Forma de escribir en braille las fórmulas y los números de las páginas."""

    nombre: str
    escritura: Escritura


CMU = Notacion("CMU", Escritura.CMU)
CON_PALABRAS = Notacion("Con palabras", Escritura.PALABRAS)
NOTACIONES = (CMU, CON_PALABRAS)


def notacion_por_defecto() -> Notacion:
    """CMU o, si su biblioteca no está disponible, con palabras."""
    return CMU if motor_disponible() else CON_PALABRAS
