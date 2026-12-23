"""Lo que se propone al guardar un trabajo en la biblioteca."""

import getpass
import re
from dataclasses import dataclass, replace

from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.fichas.modelo import Ficha
from imabraille.nucleo.proyecto import EstadoDibujo, ProyectoDocumento

from .contenido import Contenido
from .entrada import MAXIMOS, DatosEntrada, Entrada


@dataclass(frozen=True)
class Trabajo:
    """Lo que hay en una ventana. `entrada` es la de la biblioteca de la que viene, si la hay."""

    titulo: str
    contenido: Contenido
    entrada: Entrada | None = None


def autor_de(guardado: str) -> str:
    """El nombre recordado o, si no se ha escrito ninguno, el usuario de Windows."""
    if guardado:
        return guardado
    try:
        return getpass.getuser()
    except OSError:
        return ""


def tabla_de(contenido: Contenido, de_imagen: Tabla) -> Tabla:
    """Tabla braille del trabajo; las imágenes no guardan ninguna y usan `de_imagen`."""
    if isinstance(contenido, ProyectoDocumento):
        return contenido.estado.tabla
    return contenido.tabla if isinstance(contenido, Ficha | EstadoDibujo) else de_imagen


def proponer(trabajo: Trabajo, tabla: Tabla, perfil: str, autor: str) -> DatosEntrada:
    """Datos con los que se abre el diálogo: los de su entrada anterior o los que se deducen."""
    autor = _cortar(autor, MAXIMOS["autor"])
    if trabajo.entrada is not None:
        return replace(trabajo.entrada.datos, tabla=tabla, autor=autor, legibilidad=None)
    contenido, asignatura, curso = trabajo.contenido, "", ""
    if isinstance(contenido, Ficha):
        asignatura, curso = contenido.cabecera.asignatura, contenido.cabecera.curso
    textos = {"titulo": trabajo.titulo, "asignatura": asignatura, "curso": curso}
    return DatosEntrada(
        **{campo: _cortar(texto, MAXIMOS[campo]) for campo, texto in textos.items()},
        autor=autor, idioma=contenido_de(tabla).idioma, tabla=tabla, perfil=perfil)


def _cortar(texto: str, maximo: int) -> str:
    return " ".join(texto.split())[:maximo]


def separar_etiquetas(texto: str) -> tuple[str, ...]:
    """Las etiquetas escritas entre comas o puntos y comas."""
    return tuple(etiqueta.strip() for etiqueta in re.split("[,;]", texto) if etiqueta.strip())
