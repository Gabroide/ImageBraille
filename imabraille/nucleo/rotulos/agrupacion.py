"""De palabras reconocidas a rótulos, y su zona puesta a fondo antes de detectar líneas."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

import numpy as np

from imabraille.nucleo.preproceso import ResultadoPreproceso
from imabraille.nucleo.rotulos.modelo import Confianza, Origen, Rectangulo, Rotulo

# Hueco máximo entre palabras del mismo rótulo, en veces su altura.
HUECO_MAX = 1.5
# Cuánto se amplía en total la zona que se pone a fondo.
AMPLIACION = 0.2
# Alturas en píxeles por debajo de las que se confía menos en el texto.
ALTURA_FIABLE_PX = 20
ALTURA_DUDOSA_PX = 10
_SIGNOS_NORMALES = set(" .,:;-'()/ºª·°%")


@dataclass(frozen=True)
class Palabra:
    """Palabra reconocida y su zona en la imagen.

    `confianza` va de 0 a 100; None si el motor no la da (el de Windows).
    """

    texto: str
    rectangulo: Rectangulo
    confianza: float | None = None


def agrupar(lineas: Iterable[Sequence[Palabra]]) -> list[Rotulo]:
    """Une las palabras cercanas de cada línea. Descarta los signos sueltos."""
    rotulos = []
    for linea in lineas:
        palabras = sorted(
            (p for p in linea if len(p.texto) > 1 or p.texto.isalnum()),
            key=lambda p: p.rectangulo.x)
        grupo: list[Palabra] = []
        for palabra in palabras:
            if grupo and not _juntas(grupo[-1].rectangulo, palabra.rectangulo):
                rotulos.append(_rotulo(grupo))
                grupo = []
            grupo.append(palabra)
        if grupo:
            rotulos.append(_rotulo(grupo))
    return rotulos


def _juntas(izquierda: Rectangulo, derecha: Rectangulo) -> bool:
    hueco = derecha.x - (izquierda.x + izquierda.ancho)
    return hueco < HUECO_MAX * max(izquierda.alto, derecha.alto)


def _rotulo(palabras: Sequence[Palabra]) -> Rotulo:
    zona = palabras[0].rectangulo
    for palabra in palabras[1:]:
        zona = zona.unir(palabra.rectangulo)
    texto = " ".join(p.texto for p in palabras)
    altura = max(p.rectangulo.alto for p in palabras)
    return Rotulo.crear(texto, zona, _confianza(texto, altura), Origen.OCR)


def _confianza(texto: str, altura: int) -> Confianza:
    """Estimación propia: el OCR de Windows no dice lo seguro que está de cada palabra."""
    raros = any(not (c.isalnum() or c in _SIGNOS_NORMALES) for c in texto)
    if len(texto) == 1 or raros or altura < ALTURA_DUDOSA_PX:
        return Confianza.BAJA
    mezcla = any(
        any(c.isalpha() for c in p) and any(c.isdigit() for c in p) for p in texto.split())
    if len(texto) == 2 or mezcla or altura < ALTURA_FIABLE_PX:
        return Confianza.MEDIA
    return Confianza.ALTA


def combinar(previos: Iterable[Rotulo], nuevos: Iterable[Rotulo]) -> list[Rotulo]:
    """Resultado de buscar otra vez: conserva lo que el usuario escribió o decidió."""
    previos = list(previos)
    manuales = [r for r in previos if r.origen is Origen.MANUAL]
    dibujados = {r.identificador for r in previos if r.como_lineas}
    return manuales + [
        replace(r, como_lineas=r.identificador in dibujados) for r in nuevos
        if not any(r.rectangulo.toca(m.rectangulo) for m in manuales)]


def zonas_omitidas(rotulos: Iterable[Rotulo]) -> tuple[Rectangulo, ...]:
    """Zonas que no se dibujan, sin ampliar."""
    return tuple(r.rectangulo for r in rotulos if not r.como_lineas)


def poner_a_fondo(
    preproceso: ResultadoPreproceso, zonas: Iterable[Rectangulo]
) -> ResultadoPreproceso:
    """Borra las zonas, ampliadas, con el valor que tienen alrededor.

    Se hace tras el preproceso y no en la imagen para no crear bordes nuevos. Un rótulo
    claro dentro de una figura oscura se rellena de oscuro, sin abrir un hueco en ella.
    """
    gris, binaria, bordes = (
        capa.copy() for capa in (preproceso.gris, preproceso.binaria, preproceso.bordes))
    alto, ancho = gris.shape
    for zona in zonas:
        y0, y1 = _ampliar(zona.y, zona.alto, alto)
        x0, x1 = _ampliar(zona.x, zona.ancho, ancho)
        if y0 >= y1 or x0 >= x1:
            continue
        for capa in (gris, binaria):
            capa[y0:y1, x0:x1] = _alrededor(capa, y0, y1, x0, x1)
        bordes[y0:y1, x0:x1] = 0
    return replace(preproceso, gris=gris, binaria=binaria, bordes=bordes)


def _ampliar(inicio: int, largo: int, limite: int) -> tuple[int, int]:
    extra = int(np.ceil(largo * AMPLIACION / 2))
    return max(0, inicio - extra), min(limite, inicio + largo + extra)


def _alrededor(capa: np.ndarray, y0: int, y1: int, x0: int, x1: int) -> int:
    """Valor mediano del marco de un píxel que rodea la zona, o de la capa si no lo hay."""
    marco = [capa[y, x0:x1] for y in (y0 - 1, y1) if 0 <= y < capa.shape[0]]
    marco += [capa[y0:y1, x] for x in (x0 - 1, x1) if 0 <= x < capa.shape[1]]
    valores = np.sort(np.concatenate(marco) if marco else capa.ravel())
    return int(valores[len(valores) // 2])
