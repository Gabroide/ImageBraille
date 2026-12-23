"""Búsqueda en la biblioteca por texto, con filtros."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from imabraille.i18n import N_
from imabraille.nucleo.comparacion import sin_tildes

from .entrada import Entrada
from .indice import Indice


class Orden(Enum):
    """Cómo se ordenan los resultados."""

    RELEVANCIA = N_("Los más parecidos primero")
    FECHA = N_("Los más recientes primero")


@dataclass(frozen=True)
class Filtros:
    """Valores que debe tener la entrada, sin distinguir tildes ni mayúsculas. Vacío es cualquiera."""

    asignatura: str = ""
    curso: str = ""
    tema: str = ""
    etiqueta: str = ""
    idioma: str = ""
    perfil: str = ""

    def admite(self, entrada: Entrada) -> bool:
        """Si la entrada cumple todos."""
        datos = entrada.datos
        pares = [
            (getattr(self, campo), (getattr(datos, campo),))
            for campo in ("asignatura", "curso", "tema", "idioma", "perfil")]
        pares.append((self.etiqueta, datos.etiquetas))
        return all(
            not pedido.strip() or sin_tildes(pedido.strip()) in map(sin_tildes, valores)
            for pedido, valores in pares)


def valores(entradas: Iterable[Entrada]) -> dict[str, tuple[str, ...]]:
    """Lo que se ha escrito en cada campo libre de `Filtros`, sin repetir y por orden alfabético."""
    distintos: dict[str, dict[str, str]] = {
        campo: {} for campo in ("asignatura", "curso", "tema", "etiqueta")}
    for entrada in entradas:
        datos = entrada.datos
        for campo, textos in (
            ("asignatura", (datos.asignatura,)), ("curso", (datos.curso,)),
            ("tema", (datos.tema,)), ("etiqueta", datos.etiquetas),
        ):
            for texto in filter(None, textos):
                distintos[campo].setdefault(sin_tildes(texto), texto)
    return {campo: tuple(t for _, t in sorted(v.items())) for campo, v in distintos.items()}


def buscar(
    indice: Indice, texto: str = "", filtros: Filtros = Filtros(),
    orden: Orden = Orden.RELEVANCIA,
) -> list[Entrada]:
    """Entradas con todas las palabras del texto, enteras o su principio, en su última versión.

    Sin texto salen todas las que cumplen los filtros, las más recientes primero.
    """
    palabras = re.findall(r"\w+", sin_tildes(texto).replace("_", " "))
    if texto.strip() and not palabras:
        return []
    consulta = " ".join(f'"{palabra}"*' for palabra in palabras)
    entradas = [e for e in indice.ultimas(consulta or None) if filtros.admite(e)]
    if orden is Orden.FECHA or not consulta:
        entradas.sort(key=lambda e: e.momento, reverse=True)
    return entradas
