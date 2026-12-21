"""Texto editable de una página reconocida y vuelta a bloques tras la revisión.

Una línea por bloque: «# » delante de un título (tantas almohadillas como su nivel), «- »
delante de un elemento de lista y «[Imagen n]» en el lugar de cada figura. Borrar esa
línea quita la figura.
"""

import re
from collections.abc import Sequence

from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento,
    Elemento_lista,
    Imagen,
    Parrafo,
    Titulo,
)

Zona = tuple[int, int]  # inicio y fin de una palabra en el texto
_MARCA = re.compile(r"^\[[^\]\d]+ (\d+)\]$")
_TITULO = re.compile(r"^(#{1,6}) +(\S.*)$")
_LISTA = re.compile(r"^- +(\S.*)$")


def componer(
    bloques: Sequence[BloqueDocumento], dudosas: Sequence[Sequence[Zona]], imagen: str
) -> tuple[str, list[Zona]]:
    """Texto de la página y zonas de sus palabras dudosas.

    `dudosas` da, para cada bloque, las zonas dentro de su propio texto. `imagen` es la
    palabra de la marca de figura, en el idioma de la interfaz.
    """
    lineas: list[str] = []
    zonas: list[Zona] = []
    inicio = 0
    figura = 0
    for bloque, propias in zip(bloques, dudosas, strict=True):
        if isinstance(bloque, Imagen):
            figura += 1
            linea, prefijo = f"[{imagen} {figura}]", ""
        else:
            prefijo = _prefijo(bloque)
            linea = prefijo + bloque.texto
        desplazamiento = inicio + len(prefijo)
        zonas += [(desplazamiento + a, desplazamiento + b) for a, b in propias]
        lineas.append(linea)
        inicio += len(linea) + 1
    return "\n".join(lineas), zonas


def _prefijo(bloque: BloqueDocumento) -> str:
    if isinstance(bloque, Titulo):
        return "#" * bloque.nivel + " "
    return "- " if isinstance(bloque, Elemento_lista) else ""


def leer_texto(texto: str, imagenes: Sequence[Imagen]) -> list[BloqueDocumento]:
    """Bloques del texto revisado; cada figura, solo donde quede su marca y una vez."""
    bloques: list[BloqueDocumento] = []
    usadas: set[int] = set()
    for linea in texto.splitlines():
        linea = " ".join(linea.split())
        marca, titulo, lista = _MARCA.match(linea), _TITULO.match(linea), _LISTA.match(linea)
        if not linea:
            continue
        if marca and 0 < int(marca[1]) <= len(imagenes):
            if int(marca[1]) not in usadas:
                usadas.add(int(marca[1]))
                bloques.append(imagenes[int(marca[1]) - 1])
        elif titulo:
            bloques.append(Titulo(len(titulo[1]), titulo[2]))
        elif lista:
            bloques.append(Elemento_lista(1, lista[1]))
        else:
            bloques.append(Parrafo(linea))
    return bloques


def mover(antes: str, despues: str, zonas: Sequence[Zona]) -> list[Zona]:
    """Zonas tras editar el texto; las que se han tocado desaparecen (ya están corregidas).

    Lo cambiado es lo que queda entre el principio y el final comunes a los dos textos.
    """
    comun = min(len(antes), len(despues))
    principio = next((i for i in range(comun) if antes[i] != despues[i]), comun)
    final = 0
    while final < comun - principio and antes[-1 - final] == despues[-1 - final]:
        final += 1
    fin_cambio = len(antes) - final
    diferencia = len(despues) - len(antes)
    movidas = []
    for inicio, fin in zonas:
        if fin <= principio:
            movidas.append((inicio, fin))
        elif inicio >= fin_cambio:
            movidas.append((inicio + diferencia, fin + diferencia))
    return movidas
