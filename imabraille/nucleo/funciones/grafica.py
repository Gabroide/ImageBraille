"""Gráfica táctil: ejes, curvas, asíntotas, símbolos, claves, regiones y cuadrícula."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from imabraille.i18n import M_, unir
from imabraille.nucleo.claves_graficas import ClaveGrafica
from imabraille.nucleo.conversion import recorrido_de_mm
from imabraille.nucleo.legibilidad.origen import MapaOrigen, Registro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.vectorial import TipoTrazo, partes_en

from .anotaciones import dibujar_claves_curvas, rellenar_regiones
from .cortes import CortesPar, hallar_cortes, puntos_de_corte
from .ejes import CADA_LARGA, EJE_X, EJE_Y, dibujar_ejes
from .estilos import PATRON_ASINTOTA, PATRONES, aplicar_patron, zona_de_cruces
from .modelo import Curva, Grafica
from .muestreo import polilineas
from .numeros import escribir_aproximado
from .puntos import (
    PuntoNotable, es_extremo, mismo_simbolo, nombre_simbolo, prioridad, puntos_notables,
)
from .regiones import RegionFuncion
from .resultados import Estudio
from .separacion import avisos_curvas, cerca, vecinos
from .simbolos import JuegoSimbolos, Posicion, colocar
from .trazo_asintotas import rectas
from .ventana import Escala, Ventana, comprobar_ventana, con_misma_escala, marcas

MIN_PUNTOS_ASINTOTA = 3
MAX_EN_AVISO = 3
# Puntos que separan la cuadrícula de una trama, para que no parezca parte de ella.
LEJOS_DE_TRAMA = 4


@dataclass(frozen=True)
class OpcionesGrafica:
    """Qué se dibuja. Los extremos de tramo, incluidos o no, se marcan siempre."""

    puntos_notables: bool = True
    cuadricula: bool = False
    asintotas: bool = True
    misma_escala: bool = False
    simbolos: JuegoSimbolos = field(default_factory=JuegoSimbolos)


@dataclass(frozen=True)
class TrazoAsintota:
    """Asíntota que pasa por la ventana. `eje` es «x» o «y» si coincide con él y no se dibuja."""

    nombre: str
    mm: np.ndarray
    eje: str | None = None


@dataclass(frozen=True)
class GraficaTactil:
    """Dibujo, escala con la ventana usada, puntos de izquierda a derecha y avisos.

    `curva` son los trozos continuos de las curvas, en mm como las asíntotas. Si hay varias
    funciones, `cortes` son los de cada par y `claves`, las dibujadas, de arriba abajo.
    `origen` dice de qué es cada punto.
    """

    malla: MallaPuntos
    escala: Escala
    curva: tuple[np.ndarray, ...]
    asintotas: tuple[TrazoAsintota, ...]
    puntos: tuple[PuntoNotable, ...]
    avisos: tuple[str, ...]
    modelo: Grafica
    cortes: tuple[CortesPar, ...]
    claves: tuple[ClaveGrafica, ...]
    regiones: tuple[RegionFuncion, ...]
    origen: MapaOrigen


def dibujar(
    modelo: Grafica, estudios: Sequence[Estudio], ventana: Ventana, opciones: OpcionesGrafica,
    pagina: Pagina, regiones: Sequence[RegionFuncion] = (),
) -> GraficaTactil:
    """Las funciones en la ventana, con el estudio de cada una.

    Lanza `ErrorVentana` si no se puede dibujar y `ErrorFuncion` si una región no es válida.
    """
    if opciones.misma_escala:
        ventana = con_misma_escala(ventana, pagina)
    for estudio in estudios or (None,):
        comprobar_ventana(ventana, estudio, pagina)
    return _Dibujo(modelo, estudios, Escala(ventana, pagina), opciones).dibujar(tuple(regiones))


class _Dibujo:
    def __init__(
        self, modelo: Grafica, estudios: Sequence[Estudio], escala: Escala,
        opciones: OpcionesGrafica,
    ) -> None:
        self.modelo, self.estudios = modelo, estudios
        self.escala, self.ventana = escala, escala.ventana
        self.opciones = opciones
        self.malla = MallaPuntos(escala.pagina)
        self.simbolos = np.zeros((self.malla.filas, self.malla.columnas), dtype=bool)
        self.recorridos = np.zeros_like(self.simbolos)  # curvas enteras, también sus huecos
        self.avisos: list[str] = []
        self.registro = Registro()
        v = self.ventana
        self.cortes = hallar_cortes(modelo, v.x_min, v.x_max) if modelo.varias else ()

    def dibujar(self, regiones: tuple[RegionFuncion, ...]) -> GraficaTactil:
        trozos = [
            polilineas(c.funcion, e, self.escala) for c, e in zip(self.modelo.curvas, self.estudios)
        ]
        ramas = {
            self._nombre(c): [recorrido_de_mm(t, self.malla) for t in ts]
            for c, ts in zip(self.modelo.curvas, trozos)
        }
        self._curvas(ramas, trozos)
        for i, (nombre, suyas) in enumerate(ramas.items()):
            self.registro.linea(f"curva-{i}", nombre, (p for rama in suyas for p in rama))
        otros = self._ejes()
        self.registro.ejes(otros)
        asintotas = self._asintotas(otros) if self.opciones.asintotas else ()
        puntos = self._puntos()
        claves: tuple[ClaveGrafica, ...] = ()
        zonas = self.simbolos
        if self.modelo.varias:
            extremos = dict(zip((c.clave for c in self.modelo.curvas), ramas.values()))
            claves, dibujadas = dibujar_claves_curvas(self.malla, extremos)
            self.malla, zonas = dibujadas.malla, zonas | dibujadas.zonas
            self.avisos += dibujadas.avisos
            self.registro.claves(dibujadas)
        tramas, avisos = rellenar_regiones(
            regiones, self.modelo, self.estudios, self.escala, self.malla,
            zonas | self.recorridos, self.registro)
        self.avisos += avisos
        if self.opciones.cuadricula:
            self._cuadricula(zonas, tramas)
        # Las asíntotas ya se han apartado de la curva, que siempre acaba acercándose.
        ejes = {nombre: otros[nombre] for nombre in (EJE_X, EJE_Y)}
        self.avisos += avisos_curvas(ramas, ejes, self.malla.filas, self.malla.columnas)
        return GraficaTactil(
            self.malla, self.escala, tuple(t for ts in trozos for t in ts), asintotas, puntos,
            tuple(self.avisos), self.modelo, self.cortes, claves, regiones,
            self.registro.mapa(self.malla),
        )

    def _nombre(self, curva: Curva) -> str:
        return M_("la curva {clave}", clave=curva.clave) if self.modelo.varias else M_("la curva")

    def _curvas(
        self, ramas: dict[str, list[list[Posicion]]], trozos: list[list[np.ndarray]]
    ) -> None:
        """Cada una con su patrón, sin huecos alrededor de los cruces."""
        simbolo = self.opciones.simbolos.notable
        cruces = [
            self._punto(p.x.aproximado, p.y.aproximado) for par in self.cortes for p in par.puntos
            if self.ventana.y_min <= p.y.aproximado <= self.ventana.y_max
        ]
        tapado = simbolo.radio + simbolo.margen if self.opciones.puntos_notables else 0
        continuo = zona_de_cruces(cruces, tapado, self.malla.filas, self.malla.columnas)
        for curva, recorridos, suyos in zip(self.modelo.curvas, ramas.values(), trozos):
            tipo, paso = TipoTrazo[curva.estilo.name], self.malla.pagina.distancia_mm
            for recorrido, mm in zip(recorridos, suyos):
                self.registro.vectores.curva(mm, recorrido, tipo, continuo, paso)
                for punto in aplicar_patron(recorrido, PATRONES[curva.estilo], continuo):
                    self.malla.poner(*punto)
                for punto in recorrido:
                    self.recorridos[punto] = True
            if not recorridos:
                self.avisos.append(
                    M_("No hay curva {clave} en la ventana elegida.", clave=curva.clave)
                    if self.modelo.varias else M_("No hay curva en la ventana elegida."))

    def _punto(self, x: float, y: float) -> Posicion:
        return self.escala.a_punto(x, y, self.malla)

    def _ejes(self) -> dict[str, list[Posicion]]:
        """Dibuja los ejes, en el borde si el 0 no está en la ventana."""
        e = self.escala
        for eje, variable, valor in (
            (EJE_X, "y", e.y_del_eje_x), (EJE_Y, "x", e.x_del_eje_y),
        ):
            if valor != 0:
                self.avisos.append(M_(
                    "El 0 no está en la ventana: {eje} se dibuja en el borde, en "
                    "{variable} = {valor}.", eje=eje, variable=variable,
                    valor=escribir_aproximado(valor)))
        return dibujar_ejes(self.malla, self.escala, self.registro.vectores)

    def _asintotas(self, ejes: dict[str, list[Posicion]]) -> tuple[TrazoAsintota, ...]:
        """Líneas de puntos muy espaciados que dejan un punto vacío junto a la curva y los ejes."""
        ocupado = self.malla.matriz | self.recorridos
        separado = ~cv2.dilate(ocupado.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        en_ejes = {nombre: set(puntos) for nombre, puntos in ejes.items()}
        tapadas = []
        trazos = []
        halladas = [recta for estudio in self.estudios for recta in rectas(estudio, self.escala)]
        for i, (nombre, trozo) in enumerate(halladas):
            if any(np.allclose(trozo, otro) for _, otro in halladas[:i]):
                continue  # dos funciones con la misma asíntota
            recorrido = recorrido_de_mm(trozo, self.malla)
            eje = next((
                n for n, puntos in en_ejes.items()
                if all(any(v in puntos for v in vecinos(p)) for p in recorrido)
            ), None)
            trazos.append(TrazoAsintota(nombre, trozo, {EJE_X: "x", EJE_Y: "y"}.get(eje)))
            if eje is not None:
                self.avisos.append(M_(
                    "La {asintota} coincide con {eje} y no se dibuja aparte.",
                    asintota=nombre, eje=eje))
                continue
            libres = [p for p in aplicar_patron(recorrido, PATRON_ASINTOTA)
                if not cerca(ocupado, p, 1)]
            for punto in libres:
                self.malla.poner(*punto)
            self.registro.linea(f"asintota-{i}", nombre, recorrido, apartada=True)
            for parte in partes_en(trozo, separado, self.malla.pagina.distancia_mm):
                self.registro.vectores.trazo(parte, recorrido, TipoTrazo.ASINTOTA)
            if len(libres) < MIN_PUNTOS_ASINTOTA:
                tapadas.append(nombre)
        if tapadas:
            self.avisos.append(M_(
                "Tapadas por la curva, apenas se dibujan: {asintotas}.",
                asintotas=_enumerar(tapadas)))
        return tuple(trazos)

    def _puntos(self) -> tuple[PuntoNotable, ...]:
        """Coloca los símbolos; si dos no caben, manda el más importante."""
        v = self.ventana
        todos = [
            replace(p, claves=(c.clave,) if self.modelo.varias else ())
            for c, e in zip(self.modelo.curvas, self.estudios)
            for p in puntos_notables(c.funcion, e, v.x_min, v.x_max)
        ]
        todos += puntos_de_corte(self.cortes)
        todos.sort(key=lambda p: p.x.aproximado)
        if not self.opciones.puntos_notables:
            todos = [p for p in todos if es_extremo(p)]
        puntos = [p for p in todos if v.y_min <= p.y.aproximado <= v.y_max]
        if len(puntos) < len(todos):
            self.avisos.append(M_(
                "Puntos que quedan por encima o por debajo de la ventana: {cuantos}.",
                cuantos=len(todos) - len(puntos)))
        apretados = []
        colocados: list[PuntoNotable] = []
        for i in sorted(range(len(puntos)), key=lambda i: prioridad(puntos[i])):
            p = puntos[i]
            if any(mismo_simbolo(p, otro) for otro in colocados):
                continue  # dos funciones pasan por él y lo marcan igual
            simbolo = getattr(self.opciones.simbolos, nombre_simbolo(p))
            fila, columna = self._punto(p.x.aproximado, p.y.aproximado)
            if cerca(self.simbolos, (fila, columna), simbolo.radio + 1):
                puntos[i] = replace(p, dibujado=False)
                x, y = escribir_aproximado(p.x.aproximado), escribir_aproximado(p.y.aproximado)
                apretados.append(f"({x}; {y})")
                continue
            colocar(self.malla, simbolo, fila, columna)
            colocados.append(p)
            r = simbolo.radio
            exacto = self.escala.a_mm(np.array([p.x.aproximado]), np.array([p.y.aproximado]))[0]
            self.registro.simbolo(fila, columna, r, exacto, self.opciones.simbolos.tipo(simbolo))
            self.simbolos[fila - r:fila + r + 1, columna - r:columna + r + 1] = True
        if apretados:
            self.avisos.append(M_(
                "Puntos sin símbolo, por estar demasiado cerca de otro: {puntos}.",
                puntos=_enumerar(apretados)))
        return tuple(puntos)

    def _cuadricula(self, zonas: np.ndarray, tramas: np.ndarray) -> None:
        """Un punto en cada cruce de marcas largas, si no toca nada ni está en una trama."""
        v = self.ventana
        ocupado = self.malla.matriz | zonas | self.recorridos
        puestos = []
        for i in marcas(v.x_min, v.x_max, v.paso_x):
            for j in marcas(v.y_min, v.y_max, v.paso_y):
                if i % CADA_LARGA == 0 and j % CADA_LARGA == 0:
                    punto = self._punto(i * v.paso_x, j * v.paso_y)
                    if not (cerca(ocupado, punto, 1) or cerca(tramas, punto, LEJOS_DE_TRAMA)):
                        self.malla.poner(*punto)
                        puestos.append(punto)
                        self.registro.vectores.suelto(self.malla.punto_a_mm(*punto))
        self.registro.marca(puestos)


def _enumerar(textos: list[str]) -> str:
    """Los primeros y cuántos más hay."""
    resto = len(textos) - MAX_EN_AVISO
    primeros = unir(textos[:MAX_EN_AVISO], ", ")
    return M_("{primeros} y {resto} más", primeros=primeros, resto=resto) if resto > 0 else primeros
