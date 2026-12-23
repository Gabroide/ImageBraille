"""Lo que se escribe en una ficha de trabajo. No guarda nada del alumnado."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from imabraille.i18n import M_, N_
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.pagina import Pagina

from .errores import ErrorFicha
from .pautas import Pauta
from .variantes import Variantes

MAX_LINEAS_RESPUESTA = 50


class Version(Enum):
    """Para quién es la copia."""

    ALUMNO = N_("Versión del alumno")
    SOLUCIONARIO = N_("Solucionario")


@dataclass(frozen=True)
class Cabecera:
    """Las tres primeras líneas. La del nombre se escribe al componer."""

    titulo: str
    asignatura: str = ""
    curso: str = ""
    fecha: str = ""

    def __post_init__(self) -> None:
        for campo in ("titulo", "asignatura", "curso", "fecha"):
            object.__setattr__(self, campo, " ".join(getattr(self, campo).split()))
        if not self.titulo:
            raise ErrorFicha(M_("Escriba el título de la ficha."))


@dataclass(frozen=True)
class MaterialArchivo:
    """Proyecto de ImaBraille que está en el disco; se lee cada vez que se compone la ficha."""

    ruta: Path

    @property
    def nombre(self) -> str:
        """El del archivo, para los mensajes."""
        return self.ruta.name

    def leer(self) -> bytes:
        """Contenido del archivo (OSError)."""
        return self.ruta.read_bytes()


@dataclass(frozen=True)
class MaterialIncrustado:
    """Proyecto que viene dentro del archivo de la ficha."""

    nombre: str
    contenido: bytes = field(repr=False)

    def leer(self) -> bytes:
        """Contenido del archivo del proyecto."""
        return self.contenido


Material = MaterialArchivo | MaterialIncrustado


@dataclass(frozen=True)
class Ejercicio:
    """Enunciado, dibujo o documento con el que se trabaja y sitio para responder.

    La `solucion` solo sale en el solucionario, en el lugar de las líneas de respuesta. En lugar del
    `material` puede llevar una `pauta` en blanco. Con `variantes`, los datos del material cambian
    con cada alumno, y el enunciado y la solución los pueden citar: «{a}».
    """

    enunciado: str
    material: Material | None = None
    lineas_respuesta: int = 0
    solucion: str = ""
    pauta: Pauta | None = None
    variantes: Variantes | None = None

    def __post_init__(self) -> None:
        for campo in ("enunciado", "solucion"):
            object.__setattr__(self, campo, getattr(self, campo).strip())
        if not self.enunciado:
            raise ErrorFicha(M_("Escriba el enunciado del ejercicio."))
        if not 0 <= self.lineas_respuesta <= MAX_LINEAS_RESPUESTA:
            raise ErrorFicha(M_(
                "Las líneas de respuesta deben ser entre 0 y {maximo}.",
                maximo=MAX_LINEAS_RESPUESTA))
        if self.material is not None and self.pauta is not None:
            raise ErrorFicha(M_("Un ejercicio lleva un material o una pauta, no los dos."))
        if self.variantes is not None and self.material is None:
            raise ErrorFicha(M_("Las variantes necesitan una gráfica o una figura como material."))


@dataclass(frozen=True)
class Ficha:
    """Plantilla de la que salen las copias. `tabla` es la de las que no son de un alumno.

    De la `semilla` y de cada alumno dependen los datos de sus variantes.
    """

    cabecera: Cabecera
    ejercicios: tuple[Ejercicio, ...]
    pagina: Pagina
    tabla: Tabla = Tabla.ESPANOL
    semilla: int = 0
