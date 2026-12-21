"""Rótulo de una imagen: su texto, dónde está y qué se hace con él."""

import hashlib
from dataclasses import dataclass, replace
from enum import Enum

from imabraille.i18n import M_, N_


@dataclass(frozen=True)
class Rectangulo:
    """Zona de la imagen en píxeles, desde la esquina superior izquierda."""

    x: int
    y: int
    ancho: int
    alto: int

    def __post_init__(self) -> None:
        if self.ancho < 1 or self.alto < 1:
            raise ValueError(M_("La zona de un rótulo debe tener al menos un píxel."))

    @property
    def centro(self) -> tuple[float, float]:
        return self.x + self.ancho / 2, self.y + self.alto / 2

    def unir(self, otro: "Rectangulo") -> "Rectangulo":
        """El menor rectángulo que contiene los dos."""
        x, y = min(self.x, otro.x), min(self.y, otro.y)
        return Rectangulo(
            x, y, max(self.x + self.ancho, otro.x + otro.ancho) - x,
            max(self.y + self.alto, otro.y + otro.alto) - y)

    def toca(self, otro: "Rectangulo") -> bool:
        """Si las dos zonas comparten algún píxel."""
        return (
            self.x < otro.x + otro.ancho and otro.x < self.x + self.ancho
            and self.y < otro.y + otro.alto and otro.y < self.y + self.alto)


class Origen(Enum):
    """Quién ha decidido el texto: el reconocimiento o el usuario."""

    OCR = "ocr"
    MANUAL = "manual"


class Confianza(Enum):
    ALTA = N_("alta")
    MEDIA = N_("media")
    BAJA = N_("baja")


@dataclass(frozen=True)
class Rotulo:
    """El identificador no cambia al corregir el texto. Sin clave si se dibuja como líneas."""

    identificador: str
    texto: str
    rectangulo: Rectangulo
    confianza: Confianza
    origen: Origen
    como_lineas: bool = False
    clave: str = ""

    def __post_init__(self) -> None:
        if not self.texto.strip():
            raise ValueError(M_("El texto de un rótulo no puede estar vacío."))

    @classmethod
    def crear(
        cls, texto: str, rectangulo: Rectangulo, confianza: Confianza = Confianza.ALTA,
        origen: Origen = Origen.MANUAL,
    ) -> "Rotulo":
        """Rótulo nuevo, con un identificador que depende de su texto y su zona."""
        datos = f"{texto}|{rectangulo}".encode()
        return cls(
            hashlib.blake2b(datos, digest_size=5).hexdigest(), texto, rectangulo, confianza, origen)

    def con_texto(self, texto: str) -> "Rotulo":
        """Con el texto corregido por el usuario."""
        return replace(self, texto=texto, confianza=Confianza.ALTA, origen=Origen.MANUAL)
