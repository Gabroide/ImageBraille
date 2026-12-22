"""Figura táctil: líneas, ejes, símbolos, marcas, claves y rellenos en la malla."""

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from imabraille.i18n import M_, unir
from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import recorrido_de_mm, separaciones
from imabraille.nucleo.funciones.ejes import dibujar_ejes
from imabraille.nucleo.funciones.estilos import PATRONES, aplicar_patron
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.numeros import escribir_aproximado
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, Posicion, Simbolo, colocar
from imabraille.nucleo.funciones.ventana import Escala, Ventana
from imabraille.nucleo.legibilidad.origen import MapaOrigen, Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.regiones.modelo import OrigenRegion, Region
from imabraille.nucleo.regiones.tramas import avisos_de_solape, crear_texturas
from imabraille.nucleo.rotulos.claves import clave
from imabraille.nucleo.vectorial import TipoTrazo

from .elementos import Circular, Elemento, Elipse, Lineal, Poligono, TipoLinea
from .encaje import encajar
from .exactos import ErrorGeometria
from .marcas import Esquina, Lado, avisos_de_marcas, esquinas_de, lados_de
from .nombres import ClaveFigura, en_mm, lugares
from .recorte import Recorte
from .simbolos_figura import simbolos_de
from .textos import mensajes_de_nombres
from .trazado import (
    LADO_RECTO, Trazo, arco_de_angulo, cuadrado_recto, en_orden, lineas_de_marcas, marcas_de_lado,
    punta, trazos, vertices_de_punta,
)

LADO_MIN_MM = 10.0
SEPARACION_CLAVE = 4  # puntos desde el lugar hasta el centro de su clave


@dataclass(frozen=True)
class Figura:
    """Elementos en un plano. Sin `mm_por_unidad` ni `ventana`, la figura se ajusta a la página.

    `ventana` es la parte del plano que se dibuja; lo que sale de ella se recorta.
    """

    elementos: tuple[Elemento, ...]
    ejes: bool = False
    mm_por_unidad: float | None = None
    ventana: Ventana | None = None

    def __post_init__(self) -> None:
        if not self.elementos:
            raise ErrorGeometria(M_("La figura no tiene ningún elemento"))
        mm = self.mm_por_unidad
        if mm is not None and not (math.isfinite(mm) and mm > 0):
            raise ErrorGeometria(M_("La escala debe ser mayor que 0 mm por unidad"))


@dataclass(frozen=True)
class FiguraTactil:
    """Dibujo, escala, líneas de cada elemento en mm de la malla y origen de sus puntos."""

    figura: Figura
    malla: MallaPuntos
    escala: Escala
    trazos: tuple[tuple[Trazo, ...], ...]
    claves: tuple[ClaveFigura, ...]
    regiones: tuple[Region, ...]
    avisos: tuple[str, ...]
    origen: MapaOrigen


def dibujar_figura(figura: Figura, pagina: Pagina) -> FiguraTactil:
    """Lanza `ErrorGeometria` si la figura no cabe y `ErrorTraduccion` si no hay braille."""
    escala = encajar(figura.elementos, figura.ejes, figura.mm_por_unidad, pagina, figura.ventana)
    return _Dibujo(figura, escala, MallaPuntos(pagina)).dibujar({})


def dibujar_encima(
    figura: Figura, escala: Escala, malla: MallaPuntos, curvas: dict[str, list[Posicion]],
    claves_usadas: int,
) -> FiguraTactil:
    """La figura sobre una gráfica con sus ejes. `curvas` son las suyas, para los avisos."""
    return _Dibujo(figura, escala, malla.con_puntos(()), claves_usadas).dibujar(curvas)


class _Dibujo:
    def __init__(
        self, figura: Figura, escala: Escala, malla: MallaPuntos, claves_usadas: int = 0
    ) -> None:
        self.figura, self.escala = figura, escala
        self.distancia = escala.pagina.distancia_mm
        self.malla, self._claves_usadas = malla, claves_usadas
        self.registro = Registro("figura-")
        self.recorte = Recorte(escala)
        self.fuera: dict[str, None] = {}  # lo que no se dibuja, por orden
        self.nombres = mensajes_de_nombres(figura.elementos)
        self.avisos: list[str] = []

    def dibujar(self, curvas: dict[str, list[Posicion]]) -> FiguraTactil:
        elementos = self.figura.elementos
        todos = tuple(tuple(trazos(e, self.escala)) for e in elementos)
        lineas = [self._lineas(e, suyos) for e, suyos in zip(elementos, todos)]
        recorridos = {n: [p for r in rs for p in r] for n, rs in zip(self.nombres, lineas)}
        for i, (nombre, suyos) in enumerate(zip(self.nombres, todos)):
            self.registro.linea(f"elemento-{i}", nombre, recorridos[nombre])
            if suyos and not recorridos[nombre]:
                self.fuera[nombre] = None
        recorridos |= curvas
        if self.figura.ejes:
            ejes = dibujar_ejes(self.malla, self.escala, self.registro.vectores)
            self.registro.ejes(ejes)
            recorridos |= ejes
        self._simbolos()
        self._marcas(todos, lineas)
        claves, zonas = self._claves()
        regiones = self._regiones(todos, zonas)
        if self.fuera:
            self.avisos.append(M_(
                "Fuera de la ventana, no se dibujan: {nombres}.", nombres=unir(self.fuera, "; ")))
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
            self.figura, self.malla, self.escala, todos, claves, regiones, tuple(self.avisos),
            self.registro.mapa(self.malla))

    def _poner(self, puntos: list[Posicion]) -> None:
        for fila, columna in puntos:
            if 0 <= fila < self.malla.filas and 0 <= columna < self.malla.columnas:
                self.malla.poner(fila, columna)

    def _marca(self, puntos: list[Posicion], mm: np.ndarray | None = None) -> None:
        self._poner(puntos)
        self.registro.marca(puntos)
        if mm is not None:
            self.registro.vectores.trazo(mm, puntos)

    def _punto(self, mm: np.ndarray) -> Posicion:
        """Punto de la malla más cercano, sin salir de ella."""
        fila, columna = (math.floor(v / self.distancia + 0.5 + 1e-9) for v in (mm[1], mm[0]))
        return (
            min(max(fila, 0), self.malla.filas - 1), min(max(columna, 0), self.malla.columnas - 1))

    def _lineas(self, elemento: Elemento, suyos: tuple[Trazo, ...]) -> list[list[Posicion]]:
        recorridos, estilo = [], getattr(elemento, "estilo", Estilo.CONTINUA)
        for trazo in suyos:
            # Dos elementos con un mismo lado lo dibujan igual, aunque lo den en otro sentido.
            mm = en_orden(trazo.mm) if trazo.recto else trazo.mm
            partes = []
            for parte, cerrada in self.recorte.partes(mm, trazo.cerrado):
                partes.append(recorrido_de_mm(parte, self.malla, cerrada))
                self._poner(aplicar_patron(partes[-1], PATRONES[estilo]))
                self.registro.vectores.trazo(parte, partes[-1], TipoTrazo[estilo.name], cerrada)
            recorridos.append([punto for parte in partes for punto in parte])
        if isinstance(elemento, Lineal) and elemento.tipo is not TipoLinea.SEGMENTO:
            inicio, fin = suyos[0].mm
            if self.recorte.dentro(fin):
                self._punta(self._punto(fin), fin - inicio)
            if elemento.tipo is TipoLinea.RECTA and self.recorte.dentro(inicio):
                self._punta(self._punto(inicio), inicio - fin)
        return recorridos

    def _punta(self, extremo: Posicion, sentido: np.ndarray) -> None:
        puntos = punta(extremo, sentido)
        self._poner(puntos)
        self.registro.vectores.trazo_en_malla(vertices_de_punta(puntos), self.malla)

    def _simbolos(self) -> None:
        """Puntos, vértices y centros. Si dos no caben, se queda el primero."""
        puestos: dict[Posicion, Simbolo] = {}
        faltan, juego = 0, JuegoSimbolos()
        for simbolo, punto in simbolos_de(self.figura.elementos, juego):
            mm = en_mm(punto, self.escala)
            if not self.recorte.dentro(mm):
                continue
            fila, columna = self._punto(mm)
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
            self.registro.simbolo(fila, columna, simbolo.radio, mm, juego.tipo(simbolo))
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
                inicio, fin = en_orden(suyos[lado.numero].mm)
                if lado.mide is not None and np.hypot(*(fin - inicio)) < LADO_MIN_MM - 1e-6:
                    cortos.append(lado.nombre)
                if lado.iguales or lado.paralelo:
                    marcados.append(lado)
                    puntos = marcas_de_lado(
                        recorridos[lado.numero], fin - inicio, lado.iguales, lado.paralelo)
                    self._marca(puntos or [])
                    for vertices in lineas_de_marcas(puntos or [], lado.iguales):
                        self.registro.vectores.trazo_en_malla(vertices, self.malla)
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
        if not self.recorte.dentro(vertice):
            return False
        if not esquina.recto:
            arco = arco_de_angulo(vertice, uno, otro, self.distancia)
            if arco is not None:
                self._marca(recorrido_de_mm(arco, self.malla), arco)
            return arco is not None
        if min(np.hypot(*(p - vertice)) for p in (uno, otro)) <= LADO_RECTO * self.distancia:
            return False
        caras = cuadrado_recto(vertice, uno, otro, self.distancia)
        # Juntas, la conversión quitaría la esquina.
        self._marca(
            [p for c in (caras[:2], caras[1:]) for p in recorrido_de_mm(c, self.malla)], caras)
        return True

    def _claves(self) -> tuple[tuple[ClaveFigura, ...], np.ndarray]:
        """Una por nombre y sitio, en el orden de los elementos. Devuelve también sus celdas."""
        claves: list[ClaveFigura] = []
        referencias: list[ClaveGrafica] = []
        vistos: set[tuple[str, Posicion]] = set()
        for elemento in self.figura.elementos:
            for lugar in lugares(elemento, self.escala):
                if not self.recorte.dentro(lugar.mm):
                    self.fuera[lugar.nombre] = None
                    continue
                sitio = self._punto(lugar.mm)
                if (lugar.nombre, sitio) in vistos:
                    continue
                vistos.add((lugar.nombre, sitio))
                letras = clave(self._claves_usadas + len(claves))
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
        self.registro.claves(dibujadas)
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
        self.registro.tramas(texturas, self.malla)
        self.avisos += texturas.avisos
        self.avisos += avisos_de_solape(regiones, self.malla)
        return tuple(regiones)
