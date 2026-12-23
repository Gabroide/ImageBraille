"""Piezas comunes de los lectores: reunir bloques en orden y reconocer viñetas."""

import re
from collections.abc import Iterable
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.braille.texto_matematico import en_tinta
from imabraille.nucleo.imagen import ImagenNoValida, decodificar_imagen
from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento,
    Documento,
    Elemento_lista,
    Imagen,
    Parrafo,
    Titulo,
)

AVISO_NOTAS = M_("El documento tiene notas al pie o al final, que no se han cargado.")

# \uf0b7 y \uf0a7 son las viñetas de las fuentes Symbol y Wingdings.
_VINETA = re.compile("\\s*[-*•·‣▪●○◦\uf0b7\uf0a7]\\s+(\\S.*)", re.DOTALL)
_NUMERO = re.compile(r"\s*(\d{1,2}[.)]\s+\S.*)", re.DOTALL)


def texto_de_lista(linea: str) -> str | None:
    """Texto del elemento si la línea empieza por viñeta (se quita) o número (se conserva)."""
    encontrado = _VINETA.match(linea) or _NUMERO.match(linea)
    return encontrado.group(1) if encontrado else None


class Constructor:
    """Reúne los trozos de cada párrafo y los convierte en bloques.

    Una imagen en mitad de un párrafo lo divide, para conservar el orden.
    """

    def __init__(self) -> None:
        self.bloques: list[BloqueDocumento] = []
        self.avisos: list[str] = []
        self._partes: list[str | Imagen] = []

    def texto(self, trozo: str) -> None:
        """Añade texto al párrafo abierto."""
        self._partes.append(trozo)

    def imagen(self, datos: bytes, texto_alternativo: str = "") -> None:
        """Añade una imagen al párrafo abierto, o un aviso si no se puede leer."""
        alternativo = _limpiar(texto_alternativo)
        try:
            decodificar_imagen(datos, "imagen")
        except ImagenNoValida:
            self.imagen_omitida(M_("está dañada o en un formato no admitido"), alternativo)
        else:
            self._partes.append(Imagen(datos, alternativo))

    def imagen_omitida(self, causa: str, descripcion: str = "") -> None:
        """Avisa de una imagen que no se carga."""
        self.avisos.append(
            M_("La imagen «{nombre}» no se ha cargado: {causa}.",
               nombre=_limpiar(descripcion), causa=causa) if descripcion else
            M_("Una imagen no se ha cargado: {causa}.", causa=causa))

    def anadir(self, bloques: Iterable[BloqueDocumento]) -> None:
        """Cierra el párrafo abierto y añade bloques ya hechos (páginas reconocidas con OCR)."""
        self.cerrar()
        self.bloques.extend(bloques)

    def avisar(self, aviso: str) -> None:
        """Añade un aviso general, una sola vez."""
        if aviso not in self.avisos:
            self.avisos.append(aviso)

    def cerrar(self, titulo: int = 0, lista: int = 0) -> None:
        """Termina el párrafo: título o lista del nivel dado, o párrafo si ambos son 0."""
        partes, self._partes = self._partes, []
        texto = ""
        for parte in [*partes, None]:
            if isinstance(parte, str):
                texto += parte
                continue
            limpio, texto = _limpiar(texto), ""
            if limpio and titulo:
                self.bloques.append(Titulo(titulo, limpio))
            elif limpio and lista:
                self.bloques.append(Elemento_lista(lista, limpio))
            elif limpio:
                self.bloques.append(Parrafo(limpio))
            if parte is not None:
                self.bloques.append(parte)

    def documento(self, titulo: str, ruta: Path) -> Documento:
        """Documento con el título dado o, si falta, el primer título o el nombre del archivo."""
        primero = next((b.texto for b in self.bloques if isinstance(b, Titulo)), ruta.stem)
        return Documento(_limpiar(titulo) or en_tinta(primero), self.bloques, self.avisos)


def _limpiar(texto: str) -> str:
    """Deja un solo espacio entre palabras y quita guiones opcionales y marcas invisibles."""
    return " ".join(re.sub("[\u00ad\u200b\ufeff]", "", texto).split())
