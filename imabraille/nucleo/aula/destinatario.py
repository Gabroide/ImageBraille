"""Para quién es un trabajo, y sus páginas con la tabla de ese alumno."""

from collections.abc import Sequence
from dataclasses import dataclass

from imabraille.i18n import M_, Mensaje, unir
from imabraille.nucleo.braille.retraduccion import (
    cambia_paginacion, retraducir, se_puede_retraducir,
)
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaTexto
from imabraille.nucleo.legibilidad.perfiles import NOMBRES
from imabraille.nucleo.pagina import Pagina

from .alumnado import BRAILLE, Alumno, Grupo, leer_alumnos, leer_grupos
from .base_datos import conectar, ruta_base

Destinatario = Grupo | Alumno
Documentos = Sequence[Sequence[PaginaBraille]]


@dataclass(frozen=True)
class Adaptacion:
    """Las páginas para un alumno y lo que hay que decir de ellas."""

    documentos: Documentos
    aviso: Mensaje


def leer_destinatarios() -> list[Destinatario]:
    """Los grupos sin archivar, cada uno con sus alumnos detrás. Lanza `ErrorAula`."""
    if not ruta_base().exists():
        return []
    with conectar() as base:
        grupos, alumnos = leer_grupos(base), leer_alumnos(base)
    return [
        persona for grupo in grupos if not grupo.archivado
        for persona in (grupo, *(a for a in alumnos if a.grupo.id == grupo.id))]


def nombrar(destinatario: Destinatario) -> Mensaje:
    """Cómo sale en la lista «Para:»."""
    if isinstance(destinatario, Alumno):
        return destinatario.fila()
    return M_("Grupo {grupo}", grupo=destinatario.texto())


def adaptar(documentos: Documentos, alumno: Alumno, pagina: Pagina) -> Adaptacion:
    """Pasa el texto a la tabla del alumno y dice si cambia la paginación.

    Lanza `ErrorTraduccion`.
    """
    nuevos = [
        retraducir(paginas, alumno.tabla, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
        for paginas in documentos]
    textos = [p for paginas in documentos for p in paginas if isinstance(p, PaginaTexto)]
    partes = [M_("Perfil {perfil}.", perfil=M_(NOMBRES[alumno.perfil]))]
    if any(map(se_puede_retraducir, textos)):
        partes.append(M_("Texto en {braille}.", braille=M_(BRAILLE[alumno.tabla])))
        antes, ahora = sum(map(len, documentos)), sum(map(len, nuevos))
        if antes != ahora:
            partes.append(M_(
                "Cambia la paginación: antes, {antes} páginas; ahora, {ahora}.",
                antes=antes, ahora=ahora))
        elif any(map(cambia_paginacion, documentos, nuevos)):
            partes.append(M_(
                "Cambia la paginación: hay las mismas páginas, pero no empiezan en el mismo sitio."))
        else:
            partes.append(M_("La paginación no cambia."))
    if not all(map(se_puede_retraducir, textos)):
        partes.append(M_(
            "El braille abierto de un archivo o cambiado a mano conserva su tabla."))
    return Adaptacion(nuevos, unir(partes))
