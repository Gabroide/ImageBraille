"""Origen de cada punto de un gráfico: la línea, el símbolo, la trama o la clave que lo produce.

Amplía el de la conversión, que solo conoce las líneas. Cada dibujo lo apunta en un `Registro`.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import Enum, auto

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.claves_graficas import ClavesDibujadas
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.modelo import Trama
from imabraille.nucleo.regiones.tramas import Texturas, aviso_de_cantidad, mascara_de
from imabraille.nucleo.vectorial import TipoSimbolo, Vectores, Vectorial

# Un grupo de menos puntos es un fragmento y no un elemento.
PUNTOS_ELEMENTO = 3

Punto = tuple[int, int]


class Clase(Enum):
    """Qué es un elemento del dibujo."""

    LINEA = auto()
    SIMBOLO = auto()
    TRAMA = auto()
    CLAVE = auto()


class Panel(Enum):
    """Dónde se resuelve algo pendiente."""

    ROTULOS = auto()
    REGIONES = auto()


@dataclass(frozen=True)
class Elemento:
    """Lo que produce unos puntos. `nombre` es para los mensajes.

    Una línea `apartada` ya deja un punto vacío junto a las demás, como las asíntotas, y no se
    comprueba su separación. Es `borrable` si no sale de un cálculo. Un `eje` acaba a propósito en
    el borde de la página.
    """

    clase: Clase
    identificador: str
    nombre: str = field(default="", compare=False)
    trama: Trama | None = field(default=None, compare=False)
    apartada: bool = field(default=False, compare=False)
    borrable: bool = field(default=False, compare=False)
    eje: bool = field(default=False, compare=False)


@dataclass(frozen=True)
class Pendiente:
    """Aviso que dio el dibujo y panel en el que se resuelve."""

    panel: Panel
    aviso: str


@dataclass(frozen=True)
class MapaOrigen:
    """Elementos de cada punto. Sin datos, los elementos son los grupos de puntos.

    `huecos` son los puntos por los que pasa una línea sin dibujarlos: los de su patrón o los que
    ha tapado un símbolo. Con `filtrable`, las líneas dependen de los filtros de una imagen, y
    `texturas` son las suyas. `en_borde` son los puntos que llegan a propósito al borde de la
    página, como los que siguen en la hoja vecina de un gráfico repartido en varias. `vectorial` es
    el mismo dibujo en mm, para el papel microcapsulado, o None si no se conoce.
    """

    puntos: Mapping[Punto, frozenset[Elemento]] = field(default_factory=dict, repr=False)
    huecos: Mapping[Elemento, frozenset[Punto]] = field(default_factory=dict, repr=False)
    pendientes: tuple[Pendiente, ...] = ()
    texturas: Texturas | None = field(default=None, repr=False)
    filtrable: bool = False
    en_borde: frozenset[Punto] = field(default=frozenset(), repr=False)
    vectorial: Vectorial | None = field(default=None, repr=False)

    @property
    def elementos(self) -> list[Elemento]:
        """Los que tienen algún punto, sin repetir."""
        return list(dict.fromkeys(e for suyos in self.puntos.values() for e in suyos))

    def lineas(self) -> dict[Elemento, set[Punto]]:
        """Puntos por los que pasa cada línea con algún punto, también sus huecos."""
        caminos = {e: c for e, c in _caminos(self.puntos).items() if e.clase is Clase.LINEA}
        for elemento, camino in caminos.items():
            camino |= self.huecos.get(elemento, frozenset())
        return caminos

    def vigente(self, malla: MallaPuntos) -> "MapaOrigen":
        """El de una malla editada: sin los puntos borrados y con los añadidos.

        Los añadidos son de la línea que tocan o, si no tocan ninguna, un elemento nuevo.
        """
        activos = list(map(tuple, np.argwhere(malla.matriz).tolist()))
        puntos = {p: self.puntos[p] for p in activos if p in self.puntos}
        sueltos = np.zeros_like(malla.matriz, dtype=np.uint8)
        for punto in activos:
            sueltos[punto] = punto not in puntos
        grupos: dict[int, list[Punto]] = {}
        etiquetas = cv2.connectedComponents(sueltos, connectivity=8)[1]
        for fila, columna in np.argwhere(sueltos).tolist():
            grupos.setdefault(int(etiquetas[fila, columna]), []).append((fila, columna))
        nuevos = {}
        for numero, grupo in grupos.items():
            suyos = frozenset(
                e for p in grupo for v in vecinos(p) for e in puntos.get(v, ())
                if e.clase is Clase.LINEA)
            if not suyos and len(grupo) >= PUNTOS_ELEMENTO:
                suyos = frozenset({Elemento(
                    Clase.LINEA, f"suelto-{numero}", M_("un trazo suelto"), borrable=True)})
            if suyos:
                nuevos |= dict.fromkeys(grupo, suyos)
        return replace(self, puntos=puntos | nuevos)


class Registro:
    """Apunta los elementos mientras se dibujan.

    El `prefijo` distingue los de un dibujo hecho encima de otro; los ejes son los mismos. Las
    claves, los símbolos y las tramas se apuntan también en `vectores`; las líneas, quien las dibuja.
    """

    def __init__(self, prefijo: str = "", filtrable: bool = False) -> None:
        self.vectores = Vectores()
        self._prefijo, self._filtrable = prefijo, filtrable
        self._elementos: dict[Elemento, set[Punto]] = {}
        self._pendientes: list[Pendiente] = []
        self._texturas: Texturas | None = None

    def linea(
        self, identificador: str, nombre: str, camino: Iterable[Punto], *,
        apartada: bool = False, borrable: bool = False,
    ) -> None:
        """Una línea, con todos los puntos por los que pasa aunque su patrón deje huecos."""
        self._anadir(Elemento(
            Clase.LINEA, self._prefijo + identificador, nombre, apartada=apartada,
            borrable=borrable), camino)

    def ejes(self, ejes: Mapping[str, Iterable[Punto]]) -> None:
        """Líneas de los ejes, por su nombre."""
        for nombre, camino in ejes.items():
            self._anadir(Elemento(Clase.LINEA, f"eje-{nombre}", nombre, eje=True), camino)

    def simbolo(
        self, fila: int, columna: int, radio: int, mm: tuple[float, float], tipo: TipoSimbolo
    ) -> None:
        """Un símbolo centrado en un punto. `mm` es su sitio exacto."""
        lado = range(-radio, radio + 1)
        puntos = [(fila + f, columna + c) for f in lado for c in lado]
        self.marca(puntos)
        self.vectores.simbolo(mm, tipo, puntos)

    def marca(self, puntos: Iterable[Punto]) -> None:
        """Un símbolo con otra forma, como la marca de un ángulo."""
        self._anadir(
            Elemento(Clase.SIMBOLO, f"{self._prefijo}simbolo-{len(self._elementos)}"), puntos)

    def claves(self, dibujadas: ClavesDibujadas) -> None:
        """Las claves con sus guías, y los avisos de las que no caben."""
        for numero, puntos in enumerate(dibujadas.puntos):
            self._anadir(Elemento(Clase.CLAVE, f"{self._prefijo}clave-{numero}"), puntos)
        for clave, puntos in dibujadas.lugares:
            paso = dibujadas.malla.pagina.distancia_mm
            self.vectores.clave((clave.columna * paso, clave.fila * paso), clave.texto, puntos)
        self._pendientes += [Pendiente(Panel.ROTULOS, aviso) for aviso in dibujadas.avisos]

    def tramas(self, texturas: Texturas, malla: MallaPuntos) -> None:
        """Las tramas de las regiones y sus avisos. De contar las distintas se ocupa una regla."""
        self._texturas = texturas
        for region in texturas.regiones:
            if region.trama is not None:
                mascara = mascara_de(region, malla)
                puntos = [p for p in texturas.puntos if mascara[p]]
                self._anadir(
                    Elemento(
                        Clase.TRAMA, self._prefijo + region.identificador, region.nombre,
                        region.trama),
                    puntos)
                self.vectores.region(region, puntos)
        cantidad = aviso_de_cantidad(r.trama for r in texturas.regiones)
        self._pendientes += [
            Pendiente(Panel.REGIONES, aviso) for aviso in dict.fromkeys(texturas.avisos)
            if aviso != cantidad]

    def mapa(self, malla: MallaPuntos) -> MapaOrigen:
        """El origen de los puntos de la malla ya terminada."""
        return _componer(
            malla, self._elementos, tuple(self._pendientes), self._texturas, self._filtrable,
            self.vectores.vectorial(malla))

    def _anadir(self, elemento: Elemento, puntos: Iterable[Punto]) -> None:
        self._elementos.setdefault(elemento, set()).update(puntos)


def combinar(malla: MallaPuntos, debajo: MapaOrigen, encima: MapaOrigen) -> MapaOrigen:
    """El de un dibujo hecho sobre otro. `malla` es la que los reúne."""
    caminos: dict[Elemento, set[Punto]] = {}
    for mapa in (debajo, encima):
        for elemento, camino in (*_caminos(mapa.puntos).items(), *mapa.huecos.items()):
            caminos.setdefault(elemento, set()).update(camino)
    vectorial = debajo.vectorial
    if vectorial is not None and encima.vectorial is not None:
        vectorial = vectorial.con(encima.vectorial, malla)
    return _componer(
        malla, caminos, debajo.pendientes + encima.pendientes, None, False, vectorial)


def vecinos(punto: Punto) -> list[Punto]:
    """El punto y los 8 que lo rodean."""
    return [(punto[0] + f, punto[1] + c) for f in (-1, 0, 1) for c in (-1, 0, 1)]


def _caminos(puntos: Mapping[Punto, frozenset[Elemento]]) -> dict[Elemento, set[Punto]]:
    caminos: dict[Elemento, set[Punto]] = {}
    for punto, suyos in puntos.items():
        for elemento in suyos:
            caminos.setdefault(elemento, set()).add(punto)
    return caminos


def _componer(
    malla: MallaPuntos, caminos: Mapping[Elemento, set[Punto]],
    pendientes: tuple[Pendiente, ...], texturas: Texturas | None, filtrable: bool,
    vectorial: Vectorial | None,
) -> MapaOrigen:
    activos = set(map(tuple, np.argwhere(malla.matriz).tolist()))
    puntos: dict[Punto, set[Elemento]] = {}
    huecos = {}
    for elemento, camino in caminos.items():
        for punto in camino & activos:
            puntos.setdefault(punto, set()).add(elemento)
        if elemento.clase is Clase.LINEA:
            huecos[elemento] = frozenset(
                (f, c) for f, c in camino - activos
                if 0 <= f < malla.filas and 0 <= c < malla.columnas)
    return MapaOrigen(
        {p: frozenset(suyos) for p, suyos in puntos.items()}, huecos, pendientes, texturas,
        filtrable, vectorial=vectorial)
