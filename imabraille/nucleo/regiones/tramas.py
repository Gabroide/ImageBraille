"""Catálogo de tramas, relleno de las regiones en la malla, asignación automática y avisos."""

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations

import cv2
import numpy as np

from imabraille.i18n import M_, unir
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region, Trama

# Puntos sin trama junto al contorno y junto a todo lo dibujado.
MARGEN_TRAMA = 2
# Lado, en puntos libres, del menor cuadrado en el que se nota una trama.
LADO_MIN = 6
# Dos regiones a menos puntos que estos son vecinas.
DISTANCIA_VECINAS = 4
# Con más tramas distintas en la página cuesta reconocerlas.
TRAMAS_MAX = 5
# Las más distintas, primero. Pendiente de ajustar con la prueba física.
ORDEN_AUTOMATICO = (
    Trama.HORIZONTAL, Trama.DISPERSO, Trama.VERTICAL, Trama.CUADRICULA, Trama.DIAGONAL, Trama.DENSO)

# Si hay punto en cada fila y columna de la malla.
_REGLAS: dict[Trama, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
    Trama.DISPERSO: lambda f, c: (f % 4 == 0) & (c % 4 == np.where(f % 8 == 0, 0, 2)),
    Trama.DENSO: lambda f, c: (f % 2 == 0) & (c % 2 == f // 2 % 2),
    Trama.HORIZONTAL: lambda f, c: f % 3 == 0,
    Trama.VERTICAL: lambda f, c: c % 3 == 0,
    Trama.DIAGONAL: lambda f, c: (f + c) % 4 == 0,
    Trama.CUADRICULA: lambda f, c: (f % 4 == 0) | (c % 4 == 0),
}


@dataclass(frozen=True)
class Texturas:
    """Regiones del dibujo y puntos de sus tramas.

    `vecinas` da, para cada región, las posiciones de sus vecinas en `regiones`, y `pequenas`,
    los identificadores de aquellas en las que no se nota una trama.
    """

    regiones: tuple[Region, ...] = ()
    vecinas: tuple[tuple[int, ...], ...] = ()
    pequenas: frozenset[str] = frozenset()
    puntos: frozenset[tuple[int, int]] = field(default=frozenset(), repr=False)
    avisos: tuple[str, ...] = ()


def patron(trama: Trama, filas: int, columnas: int) -> np.ndarray:
    """La trama en toda la malla: un mosaico que empieza en el primer punto."""
    return _REGLAS[trama](*np.indices((filas, columnas)))


def crear_texturas(
    regiones: Sequence[Region], malla: MallaPuntos, zonas: np.ndarray | None = None
) -> Texturas:
    """Rellena las regiones con trama, lejos de lo que ya hay en la malla.

    `zonas` marca otros lugares que deben quedar libres, como las celdas de las claves.
    """
    ocupados = malla.matriz if zonas is None else malla.matriz | zonas
    mascaras = [mascara_de(region, malla) for region in regiones]
    pequenas = set()
    puntos = np.zeros_like(malla.matriz)
    for region, mascara in zip(regiones, mascaras):
        libre = mascara & ~_dilatar(ocupados | ~mascara, MARGEN_TRAMA)
        if not _se_nota(libre):
            pequenas.add(region.identificador)
        if region.trama is not None:
            puntos |= libre & patron(region.trama, malla.filas, malla.columnas)
    vecinas = _vecinas(mascaras)
    return Texturas(
        tuple(regiones), vecinas, frozenset(pequenas),
        frozenset((int(f), int(c)) for f, c in np.argwhere(puntos)),
        tuple(_avisos(regiones, vecinas, pequenas)))


def mascara_de(region: Region, malla: MallaPuntos) -> np.ndarray:
    """Puntos de la malla dentro de la región, sin los huecos."""
    mascara = np.zeros((malla.filas, malla.columnas), np.uint8)
    for valor, poligono in ((1, region.exterior), *((0, h) for h in region.huecos)):
        # Coordenadas con 4 bits de fracción de punto.
        vertices = np.rint(np.array(poligono) / malla.pagina.distancia_mm * 16).astype(np.int32)
        cv2.fillPoly(mascara, [vertices], valor, shift=4)
    return mascara.astype(bool)


def avisos_de_solape(regiones: Sequence[Region], malla: MallaPuntos) -> list[str]:
    """Regiones con partes comunes, donde se mezclan sus tramas."""
    mascaras = [(r.nombre, mascara_de(r, malla).astype(np.uint8)) for r in regiones]
    return [
        M_("Los rellenos se mezclan donde se solapan: {uno} y {otro}.", uno=uno, otro=otro)
        for (uno, a), (otro, b) in combinations(mascaras, 2)
        if cv2.erode(a & b, np.ones((3, 3), np.uint8)).any()]  # no solo un lado común


def _dilatar(mascara: np.ndarray, radio: int) -> np.ndarray:
    nucleo = np.ones((2 * radio + 1, 2 * radio + 1), np.uint8)
    return cv2.dilate(mascara.astype(np.uint8), nucleo).astype(bool)


def _se_nota(libre: np.ndarray) -> bool:
    """Si cabe un cuadrado de `LADO_MIN` puntos libres."""
    con_borde = np.pad(libre, LADO_MIN).astype(np.uint8)
    return bool(cv2.erode(con_borde, np.ones((LADO_MIN, LADO_MIN), np.uint8)).any())


def _vecinas(mascaras: list[np.ndarray]) -> tuple[tuple[int, ...], ...]:
    if not mascaras:
        return ()
    todas = np.stack([m.ravel() for m in mascaras])
    vecinas: list[set[int]] = [set() for _ in mascaras]
    for numero, mascara in enumerate(mascaras):
        cerca = np.flatnonzero(_dilatar(mascara, DISTANCIA_VECINAS - 1).ravel())
        for otra in np.flatnonzero(todas[:, cerca].any(axis=1)).tolist():
            if otra != numero:
                vecinas[numero].add(otra)
                vecinas[otra].add(numero)
    return tuple(tuple(sorted(v)) for v in vecinas)


def _avisos(
    regiones: Sequence[Region], vecinas: tuple[tuple[int, ...], ...], pequenas: set[str]
) -> Iterable[str]:
    for numero, region in enumerate(regiones):
        if region.trama is None:
            continue
        for otra in vecinas[numero]:
            # Dos partes con el mismo nombre son la misma región.
            separadas = not region.nombre or regiones[otra].nombre != region.nombre
            if otra > numero and separadas and regiones[otra].trama is region.trama:
                yield M_(
                    "Las regiones {una} y {otra} son vecinas y llevan la misma trama, {trama}.",
                    una=_cual(numero, region), otra=_cual(otra, regiones[otra]),
                    trama=M_(region.trama.value))
        if region.identificador in pequenas:
            cual = _cual(numero, region)
            if region.nombre and region.origen is OrigenRegion.IMAGEN:
                yield M_(
                    "La región {region}, {nombre}, es demasiado pequeña para que se note la trama.",
                    region=cual, nombre=region.nombre)
            else:
                yield M_(
                    "La región {region} es demasiado pequeña para que se note la trama.",
                    region=cual)
    cantidad = aviso_de_cantidad(r.trama for r in regiones)
    if cantidad is not None:
        yield cantidad


def aviso_de_cantidad(tramas: Iterable[Trama | None], maximo: int = TRAMAS_MAX) -> str | None:
    """Aviso si hay más tramas distintas de las que se reconocen, o None."""
    distintas = len(set(tramas) - {None})
    if distintas <= maximo:
        return None
    return M_(
        "Hay {distintas} tramas distintas en la página. Con más de {maximo} cuesta "
        "reconocerlas.", distintas=distintas, maximo=maximo)


def _cual(numero: int, region: Region) -> str:
    """El número o, en una gráfica, donde una región puede tener varias partes, el nombre."""
    if region.origen is OrigenRegion.GRAFICA:
        return unir(("«", region.nombre, "»"), "")
    return str(numero + 1)


def asignar_tramas(texturas: Texturas, maximo: int = TRAMAS_MAX) -> dict[str, Trama]:
    """Trama, por identificador, para las regiones que no la tienen y en las que se nota.

    Evita la de sus vecinas y, mientras no pasen de `maximo`, repetir tramas en la página.
    """
    actuales = [region.trama for region in texturas.regiones]
    nuevas: dict[str, Trama] = {}
    for numero, region in enumerate(texturas.regiones):
        if region.trama is not None or region.identificador in texturas.pequenas:
            continue
        usos = Counter(t for t in actuales if t is not None)
        prohibidas = {actuales[v] for v in texturas.vecinas[numero]}
        trama = min(
            ORDEN_AUTOMATICO,
            key=lambda t: (
                t in prohibidas, t not in usos and len(usos) >= maximo, usos[t],
                ORDEN_AUTOMATICO.index(t)))
        actuales[numero] = nuevas[region.identificador] = trama
    return nuevas


def reasignar_tramas(texturas: Texturas, maximo: int) -> dict[str, Trama]:
    """Trama nueva, por identificador, para las regiones que no llevan las `maximo` más usadas."""
    usos = Counter(r.trama for r in texturas.regiones if r.trama is not None)
    conservadas = {trama for trama, _ in usos.most_common(maximo)}
    cambian = {
        r.identificador for r in texturas.regiones
        if r.trama is not None and r.trama not in conservadas}
    sin_ellas = replace(texturas, regiones=tuple(
        replace(r, trama=None) if r.identificador in cambian else r for r in texturas.regiones))
    return {i: t for i, t in asignar_tramas(sin_ellas, maximo).items() if i in cambian}


def leyenda_tramas(regiones: Iterable[Region]) -> list[str]:
    """Una frase por trama: «Rayado horizontal: Francia, Italia y 1 región sin nombre»."""
    grupos: dict[Trama, list[str]] = {}
    for region in regiones:
        if region.trama is not None:
            grupos.setdefault(region.trama, []).append(region.nombre)
    frases = []
    for trama, todos in grupos.items():
        nombres = list(dict.fromkeys(n for n in todos if n))
        sin_nombre = todos.count("")
        if sin_nombre:
            nombres.append(
                "1 región sin nombre" if sin_nombre == 1 else f"{sin_nombre} regiones sin nombre")
        frases.append(f"{trama.value.capitalize()}: {enumerar(nombres)}")
    return frases


def enumerar(partes: Sequence[str]) -> str:
    """«a», «a y b» o «a, b y c»."""
    if len(partes) < 2:
        return unir(partes)
    return M_("{primeros} y {ultimo}", primeros=unir(partes[:-1], ", "), ultimo=partes[-1])
