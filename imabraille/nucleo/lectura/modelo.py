"""Documento leído de un archivo: título y bloques en el orden de lectura.

Los textos pueden llevar fórmulas incrustadas (`texto_matematico`).
"""

from dataclasses import dataclass, field


class ErrorDocumento(ValueError):
    """El archivo no se puede leer como documento. El mensaje es para el usuario."""


@dataclass(frozen=True)
class Titulo:
    """Título de sección; el nivel 1 es el más alto."""

    nivel: int
    texto: str


@dataclass(frozen=True)
class Parrafo:
    """Párrafo de texto corrido, sin saltos de línea."""

    texto: str


@dataclass(frozen=True)
class Elemento_lista:
    """Elemento de una lista, sin su viñeta; el nivel 1 es el exterior."""

    nivel: int
    texto: str


@dataclass(frozen=True)
class Imagen:
    """Imagen con los bytes de su archivo (PNG, JPG…), legible con `decodificar_imagen`."""

    datos: bytes = field(repr=False)
    texto_alternativo: str = ""
    incluida: bool = True


BloqueDocumento = Titulo | Parrafo | Elemento_lista | Imagen


@dataclass
class Documento:
    """Contenido de un documento y avisos sobre lo que no se ha podido leer."""

    titulo: str
    bloques: list[BloqueDocumento] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
