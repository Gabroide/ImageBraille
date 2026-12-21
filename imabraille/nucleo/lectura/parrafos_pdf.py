"""Reconstrucción de párrafos, títulos y listas a partir de las líneas de un PDF.

Un PDF solo guarda letras con su posición. Las medidas van en puntos de PDF,
con la y hacia arriba; la de una línea es la de su base.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from imabraille.nucleo.lectura.constructor import texto_de_lista

# Un título debe ser al menos así de mayor que el texto normal.
PROPORCION_TITULO = 1.15
LARGO_MAX_TITULO = 200
_FIN_DE_FRASE = tuple(".:;!?…»”\")")


@dataclass(frozen=True)
class LineaPdf:
    """Línea, o párrafo ya unido, con su posición y su tamaño de letra."""

    texto: str
    x0: float
    x1: float
    y: float
    tamano: float


def agrupar(lineas: Sequence[LineaPdf]) -> list[LineaPdf]:
    """Une las líneas de cada párrafo; la y es la de la primera línea."""
    lineas = _unir_fragmentos(lineas)
    habitual = _interlinea(lineas)
    derecha = max((linea.x1 for linea in lineas), default=0.0)
    grupos: list[list[LineaPdf]] = []
    for linea in lineas:
        if grupos and not _empieza_parrafo(grupos[-1], linea, habitual, derecha):
            grupos[-1].append(linea)
        else:
            grupos.append([linea])
    return [_parrafo(grupo) for grupo in grupos]


def niveles_de_titulo(parrafos: Sequence[LineaPdf]) -> list[int]:
    """Nivel de título de cada párrafo, o 0: la letra más grande es el nivel 1."""
    letras: Counter[int] = Counter()
    for parrafo in parrafos:
        letras[round(parrafo.tamano)] += len(parrafo.texto)
    normal = max(letras, key=letras.__getitem__, default=0)
    tamanos = [
        round(p.tamano)
        if p.tamano >= normal * PROPORCION_TITULO and len(p.texto) <= LARGO_MAX_TITULO else 0
        for p in parrafos
    ]
    orden = sorted(set(tamanos) - {0}, reverse=True)
    return [min(6, orden.index(tamano) + 1) if tamano else 0 for tamano in tamanos]


def posicion_de_imagen(parrafos: Sequence[LineaPdf], x0: float, x1: float, y: float) -> int:
    """Índice del párrafo ante el que va una imagen centrada en la altura `y`."""
    debajo = [i for i, parrafo in enumerate(parrafos) if parrafo.y < y]
    # Con varias columnas manda la columna de la imagen.
    en_columna = [i for i in debajo if parrafos[i].x0 < x1 and parrafos[i].x1 > x0]
    return min(en_columna or debajo, default=len(parrafos))


def _unir_fragmentos(lineas: Sequence[LineaPdf]) -> list[LineaPdf]:
    """Junta los trozos seguidos que están a la misma altura, como viñeta y texto."""
    unidas: list[LineaPdf] = []
    for linea in lineas:
        anterior = unidas[-1] if unidas else None
        if (anterior and abs(anterior.y - linea.y) < 0.3 * anterior.tamano
                and linea.x0 >= anterior.x1 - 1):
            unidas[-1] = LineaPdf(f"{anterior.texto} {linea.texto}", anterior.x0, linea.x1,
                                  anterior.y, max(anterior.tamano, linea.tamano))
        else:
            unidas.append(linea)
    return unidas


def _interlinea(lineas: Sequence[LineaPdf]) -> float:
    """Separación entre líneas de un mismo párrafo: el primer cuartil de todas."""
    pasos = sorted(a.y - b.y for a, b in zip(lineas, lineas[1:]) if a.y > b.y)
    return pasos[len(pasos) // 4] if pasos else 0.0


def _empieza_parrafo(
    grupo: Sequence[LineaPdf], linea: LineaPdf, habitual: float, derecha: float
) -> bool:
    anterior = grupo[-1]
    if texto_de_lista(linea.texto) is not None:
        return True
    if abs(linea.tamano - anterior.tamano) > 0.1 * anterior.tamano:
        return True
    termina_frase = anterior.texto.endswith(_FIN_DE_FRASE)
    paso = anterior.y - linea.y
    if paso <= 0:  # Sube: columna siguiente.
        return termina_frase
    if paso > 1.3 * habitual or paso > 2.5 * linea.tamano:
        return True
    es_lista = texto_de_lista(grupo[0].texto) is not None
    if not es_lista and linea.x0 - anterior.x0 > 0.8 * linea.tamano:
        return True  # Sangría de primera línea.
    # La primera palabra cabía en la línea anterior: el corte es a propósito.
    palabra = len(linea.texto.split(maxsplit=1)[0]) + 1
    ancho_letra = (linea.x1 - linea.x0) / len(linea.texto)
    return termina_frase and anterior.x1 + 1.5 * palabra * ancho_letra < derecha


def _parrafo(grupo: Sequence[LineaPdf]) -> LineaPdf:
    texto = grupo[0].texto
    for linea in grupo[1:]:
        if texto.endswith("-") and texto[-2:-1].isalpha():
            # «Madrid-Barcelona» o «covid-19» conservan el guion.
            texto = (texto[:-1] if linea.texto[0].islower() else texto) + linea.texto
        else:
            texto += f" {linea.texto}"
    return LineaPdf(texto, min(linea.x0 for linea in grupo), max(linea.x1 for linea in grupo),
                    grupo[0].y, grupo[0].tamano)
