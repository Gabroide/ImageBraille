"""Figura táctil: líneas, ejes, símbolos, marcas, claves y rellenos en la malla."""

import math
from collections import Counter
from dataclasses import dataclass
from itertools import combinations

import cv2
import numpy as np

from imabraille.i18n import M_, unir
from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import recorrido_de_mm, separaciones
from imabraille.nucleo.funciones.ejes import dibujar_ejes
from imabraille.nucleo.funciones.numeros import escribir_aproximado
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, Posicion, Simbolo, colocar
from imabraille.nucleo.funciones.ventana import Escala
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region
from imabraille.nucleo.regiones.tramas import crear_texturas, mascara_de
from imabraille.nucleo.rotulos.claves import clave

from .elementos import Circular, Elemento, Elipse, Lineal, Poligono, Punto, TipoLinea
from .encaje import encajar
from .exactos import ErrorGeometria
from .marcas import Esquina, Lado, avisos_de_marcas, esquinas_de, lados_de
from .nombres import en_mm, lugares
from .textos import mensajes_de_nombres
from .trazado import (
    LADO_RECTO, Trazo, arco_de_angulo, cuadrado_recto, marcas_de_lado, punta, trazos,
)

LADO_MIN_MM = 10.0
SEPARACION_CLAVE = 4  # puntos desde el lugar hasta el centro de su clave


@dataclass(frozen=True)
class Figura:
    """Elementos en un plano. Sin `mm_por_unidad`, la figura se ajusta a la página."""

    elementos: tuple[Elemento, ...]
    ejes: bool = False
    mm_por_unidad: float | None = None

    def __post_init__(self) -> None:
        if not self.elementos:
            raise ErrorGeometria(M_("La figura no tiene ningún elemento"))
        mm = self.mm_por_unidad
        if mm is not None and not (math.isfinite(mm) and mm > 0):
            raise ErrorGeometria(M_("La escala debe ser mayor que 0 mm por unidad"))


@dataclass(frozen=True)
class ClaveFigura:
    """Clave, lo que nombra («vertice», como clave de texto, y «A») y el punto donde está eso."""

    clave: str
    que: str
    nombre: str
    fila: int
    columna: int


@dataclass(frozen=True)
class FiguraTactil:
    """Dibujo con su escala; `trazos` son las líneas de cada elemento, en mm de la malla."""

    figura: Figura
    malla: MallaPuntos
    escala: Escala
    trazos: tuple[tuple[Trazo, ...], ...]
    claves: tuple[ClaveFigura, ...]
    regiones: tuple[Region, ...]
    avisos: tuple[str, ...]


def dibujar_figura(figura: Figura, pagina: Pagina) -> FiguraTactil:
    """Lanza `ErrorGeometria` si la figura no cabe y `ErrorTraduccion` si no hay braille."""
    escala = encajar(figura.elementos, figura.ejes, figura.mm_por_unidad, pagina)
    return _Dibujo(figura, escala).dibujar()


class _Dibujo:
    def __init__(self, figura: Figura, escala: Escala) -> None:
        self.figura, self.escala = figura, escala
        self.distancia = escala.pagina.distancia_mm
        self.malla = MallaPuntos(escala.pagina)
        self.nombres = mensajes_de_nombres(figura.elementos)
        self.avisos: list[str] = []

    def dibujar(self) -> FiguraTactil:
        elementos = self.figura.elementos
        todos = tuple(tuple(trazos(e, self.escala)) for e in elementos)
        lineas = [self._lineas(e, suyos) for e, suyos in zip(elementos, todos)]
        recorridos = {n: [p for r in rs for p in r] for n, rs in zip(self.nombres, lineas)}
        if self.figura.ejes:
            recorridos |= dibujar_ejes(self.malla, self.escala)
        self._simbolos()
        self._marcas(todos, lineas)
        claves, zonas = self._claves()
        regiones = self._regiones(todos, zonas)
        for uno, otro in dict.fromkeys(
            a.lineas for a in separaciones(recorridos, self.malla.filas, self.malla.columnas)
        ):
            self.avisos.append(M_(
                "Demasiado juntos, con un solo punto vacío entre ellos: {uno} y {otro}.",
                uno=uno, otro=otro))
        if self.figura.mm_por_unidad is not None:
            self.avisos.append(M_(
                "A escala real, los puntos de la malla redondean las posiciones: al medir con "
                "regla puede haber hasta {mm} mm de diferencia.",
                mm=escribir_aproximado(self.distancia)))
        return FiguraTactil(
            self.figura, self.malla, self.escala, todos, claves, regiones, tuple(self.avisos))

    def _poner(self, puntos: list[Posicion]) -> None:
        for fila, columna in puntos:
            if 0 <= fila < self.malla.filas and 0 <= columna < self.malla.columnas:
                self.malla.poner(fila, columna)

    def _punto(self, mm: np.ndarray) -> Posicion:
        """Punto de la malla más cercano, sin salir de ella."""
        fila, columna = (math.floor(v / self.distancia + 0.5 + 1e-9) for v in (mm[1], mm[0]))
        return (
            min(max(fila, 0), self.malla.filas - 1), min(max(columna, 0), self.malla.columnas - 1))

    def _lineas(self, elemento: Elemento, suyos: tuple[Trazo, ...]) -> list[list[Posicion]]:
        recorridos = []
        for trazo in suyos:
            # Dos elementos con un mismo lado lo dibujan igual, aunque lo den en otro sentido.
            mm = _en_orden(trazo.mm) if trazo.recto else trazo.mm
            recorridos.append(recorrido_de_mm(mm, self.malla, trazo.cerrado))
            self._poner(recorridos[-1])
        if isinstance(elemento, Lineal) and elemento.tipo is not TipoLinea.SEGMENTO:
            inicio, fin = suyos[0].mm
            self._poner(punta(self._punto(fin), fin - inicio))
            if elemento.tipo is TipoLinea.RECTA:
                self._poner(punta(self._punto(inicio), inicio - fin))
        return recorridos

    def _simbolos(self) -> None:
        """Puntos, vértices y centros. Si dos no caben, se queda el primero."""
        puestos: dict[Posicion, Simbolo] = {}
        faltan = 0
        for simbolo, punto in _simbolos_de(self.figura.elementos, JuegoSimbolos()):
            fila, columna = self._punto(en_mm(punto, self.escala))
            if (fila, columna) in puestos:
                continue
            if any(
                max(abs(fila - f), abs(columna - c)) <= simbolo.radio + otro.radio + 1
                for (f, c), otro in puestos.items()
            ):
                faltan += 1
                continue
            colocar(self.malla, simbolo, fila, columna)
            puestos[fila, columna] = simbolo
        if faltan:
            self.avisos.append(M_(
                "Puntos sin símbolo, por estar demasiado cerca de otro: {puntos}.", puntos=faltan))

    def _marcas(
        self, todos: tuple[tuple[Trazo, ...], ...], lineas: list[list[list[Posicion]]]
    ) -> None:
        sin_sitio: list[str] = []
        cortos: list[str] = []
        marcados: list[Lado] = []
        for elemento, nombre, suyos, recorridos in zip(
            self.figura.elementos, self.nombres, todos, lineas
        ):
            for lado in lados_de(elemento, nombre):
                inicio, fin = _en_orden(suyos[lado.numero].mm)
                if lado.mide is not None and np.hypot(*(fin - inicio)) < LADO_MIN_MM - 1e-6:
                    cortos.append(lado.nombre)
                if lado.iguales or lado.paralelo:
                    marcados.append(lado)
                    puntos = marcas_de_lado(
                        recorridos[lado.numero], fin - inicio, lado.iguales, lado.paralelo)
                    self._poner(puntos or [])
                    sin_sitio += [] if puntos else [lado.nombre]
            sin_sitio += [e.nombre for e in esquinas_de(elemento, nombre) if not self._esquina(e)]
        if cortos:
            self.avisos.append(M_(
                "Miden menos de {minimo:.0f} mm en el papel y cuesta seguirlos: {lados}.",
                minimo=LADO_MIN_MM, lados=unir(cortos, "; ")))
        if sin_sitio:
            self.avisos.append(M_(
                "Marcas que no caben y no se dibujan: {marcas}.", marcas=unir(sin_sitio, "; ")))
        self.avisos += avisos_de_marcas(marcados)

    def _esquina(self, esquina: Esquina) -> bool:
        """Dibuja la marca del ángulo. False si los lados son demasiado cortos."""
        vertice, uno, otro = (
            en_mm(p, self.escala) for p in (esquina.vertice, esquina.uno, esquina.otro))
        if not esquina.recto:
            arco = arco_de_angulo(vertice, uno, otro, self.distancia)
            if arco is not None:
                self._poner(recorrido_de_mm(arco, self.malla))
            return arco is not None
        if min(np.hypot(*(p - vertice)) for p in (uno, otro)) <= LADO_RECTO * self.distancia:
            return False
        caras = cuadrado_recto(vertice, uno, otro, self.distancia)
        for cara in (caras[:2], caras[1:]):  # juntas, la conversión quitaría la esquina
            self._poner(recorrido_de_mm(cara, self.malla))
        return True

    def _claves(self) -> tuple[tuple[ClaveFigura, ...], np.ndarray]:
        """Una por nombre y sitio, en el orden de los elementos. Devuelve también sus celdas."""
        claves: list[ClaveFigura] = []
        referencias: list[ClaveGrafica] = []
        vistos: set[tuple[str, Posicion]] = set()
        for elemento in self.figura.elementos:
            for lugar in lugares(elemento, self.escala):
                sitio = self._punto(lugar.mm)
                if (lugar.nombre, sitio) in vistos:
                    continue
                vistos.add((lugar.nombre, sitio))
                letras = clave(len(claves))
                claves.append(ClaveFigura(letras, lugar.que, lugar.nombre, *sitio))
                aparte = lugar.mm + SEPARACION_CLAVE * self.distancia * lugar.hacia
                referencias.append(ClaveGrafica(letras, *self._punto(aparte)))
        repetidos = [n for n, veces in Counter(c.nombre for c in claves).items() if veces > 1]
        if repetidos:
            self.avisos.append(M_(
                "Nombres que están en más de un sitio: {nombres}.", nombres=", ".join(repetidos)))
        dibujadas = dibujar_claves(self.malla, referencias)
        self.malla = dibujadas.malla
        self.avisos += dibujadas.avisos
        return tuple(claves), dibujadas.zonas

    def _regiones(
        self, todos: tuple[tuple[Trazo, ...], ...], zonas: np.ndarray
    ) -> tuple[Region, ...]:
        """Rellena las figuras con trama, lejos de las líneas y de las claves."""
        regiones = []
        for i, (elemento, suyos) in enumerate(zip(self.figura.elementos, todos)):
            if isinstance(elemento, Poligono | Circular | Elipse) and elemento.trama:
                borde = suyos[0].mm if len(suyos) == 1 else np.array([t.mm[0] for t in suyos])
                regiones.append(Region(
                    f"elemento-{i}", tuple((float(x), float(y)) for x, y in borde),
                    nombre=self.nombres[i], trama=elemento.trama, origen=OrigenRegion.GRAFICA))
        texturas = crear_texturas(regiones, self.malla, zonas)
        self._poner(list(texturas.puntos))
        self.avisos += texturas.avisos
        mascaras = [(r.nombre, mascara_de(r, self.malla).astype(np.uint8)) for r in regiones]
        for (uno, a), (otro, b) in combinations(mascaras, 2):
            if cv2.erode(a & b, np.ones((3, 3), np.uint8)).any():  # no solo un lado común
                self.avisos.append(M_(
                    "Los rellenos se mezclan donde se solapan: {uno} y {otro}.",
                    uno=uno, otro=otro))
        return tuple(regiones)


def _en_orden(mm: np.ndarray) -> np.ndarray:
    """El segmento de izquierda a derecha o, si es vertical, de arriba abajo."""
    return np.array(sorted(np.round(mm, 6).tolist()))


def _simbolos_de(
    elementos: tuple[Elemento, ...], juego: JuegoSimbolos
) -> list[tuple[Simbolo, Punto]]:
    pedidos: list[tuple[Simbolo, Punto]] = []
    for e in elementos:
        if isinstance(e, Punto):
            pedidos.append((juego.incluido, e))
        elif isinstance(e, Lineal) and e.marcar_puntos:
            pedidos += [(juego.incluido, p) for p in (e.inicio, e.fin)]
        elif isinstance(e, Poligono):
            pedidos += [(juego.incluido, v) for v in e.vertices if e.marcar_vertices]
            pedidos += [(juego.notable, e.centro)] if e.marcar_centro else []
        elif isinstance(e, Circular | Elipse) and (e.marcar_centro or e.centro.nombre):
            pedidos.append((juego.notable, e.centro))
    return pedidos
