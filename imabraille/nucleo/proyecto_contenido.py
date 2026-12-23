"""Contenido de un documento tal como se guarda en el JSON de su proyecto."""

from collections.abc import Callable
from dataclasses import dataclass

from imabraille.i18n import M_
from imabraille.nucleo.braille.texto_matematico import lleva_formulas
from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento, Documento, Elemento_lista, Imagen, Parrafo, Titulo,
)
from imabraille.nucleo.serializacion import DatosNoValidos


@dataclass(frozen=True)
class BloqueGuardado:
    """`texto` es el texto alternativo en las imágenes; `nivel`, 0 si no hay niveles."""

    tipo: str
    nivel: int
    texto: str

    @classmethod
    def desde_bloque(cls, bloque: BloqueDocumento) -> "BloqueGuardado":
        match bloque:
            case Titulo(nivel, texto):
                return cls("titulo", nivel, texto)
            case Elemento_lista(nivel, texto):
                return cls("lista", nivel, texto)
            case Imagen():
                return cls("imagen", 0, bloque.texto_alternativo)
        return cls("parrafo", 0, bloque.texto)


@dataclass(frozen=True)
class ContenidoGuardado:
    """Las imágenes van aparte, numeradas desde 1."""

    titulo: str
    bloques: tuple[BloqueGuardado, ...]
    avisos: tuple[str, ...]

    @property
    def lleva_formulas(self) -> bool:
        """Si algún texto lleva fórmulas, que las versiones anteriores no saben leer."""
        return any(lleva_formulas(bloque.texto) for bloque in self.bloques)

    @classmethod
    def desde_documento(cls, documento: Documento) -> "ContenidoGuardado":
        return cls(
            documento.titulo, tuple(map(BloqueGuardado.desde_bloque, documento.bloques)),
            tuple(documento.avisos))

    def a_documento(self, imagen: Callable[[int], bytes]) -> Documento:
        """`imagen` da el contenido de cada una por su número. Lanza `DatosNoValidos`."""
        bloques: list[BloqueDocumento] = []
        imagenes = 0
        for bloque in self.bloques:
            match bloque.tipo:
                case "titulo":
                    bloques.append(Titulo(bloque.nivel, bloque.texto))
                case "lista":
                    bloques.append(Elemento_lista(bloque.nivel, bloque.texto))
                case "parrafo":
                    bloques.append(Parrafo(bloque.texto))
                case "imagen":
                    imagenes += 1
                    bloques.append(Imagen(imagen(imagenes), bloque.texto))
                case _:
                    raise DatosNoValidos(M_("Bloque desconocido: «{tipo}».", tipo=bloque.tipo))
        return Documento(self.titulo, bloques, list(self.avisos))
