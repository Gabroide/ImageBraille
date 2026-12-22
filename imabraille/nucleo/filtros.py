"""Filtros que deciden qué líneas detectadas se convierten en puntos."""

import unicodedata
from dataclasses import dataclass, field, replace
from enum import Enum

import cv2
import numpy as np

from imabraille.i18n import M_, N_
from imabraille.nucleo.linea import Color, Linea, Orientacion
from imabraille.nucleo.preproceso import OpcionesPreproceso, Umbral
from imabraille.nucleo.trazado import ModoDeteccion

# Longitud por debajo de la cual una línea se considera ruido.
RUIDO_MM = 3.0


class Situacion(Enum):
    TODAS = N_("todas")
    EXTERIORES = N_("solo contornos exteriores")
    INTERIORES = N_("solo líneas interiores")


@dataclass(frozen=True)
class OpcionesFiltro:
    """Filtros de la especificación, combinados con Y.

    `modo` no lo aplica `filtrar`: cambiarlo obliga a repetir la detección.
    Grosores en píxeles de la imagen (None = sin límite); longitud y
    tolerancia de simplificación en mm de papel (tolerancia 0 = sin simplificar).
    """

    modo: ModoDeteccion = ModoDeteccion.TRAZOS
    longitud_min_mm: float = RUIDO_MM
    grosor_min_px: float | None = None
    grosor_max_px: float | None = None
    contraste_min: float = 0.0
    orientaciones: frozenset[Orientacion] = field(default_factory=lambda: frozenset(Orientacion))
    colores: frozenset[Color] = field(default_factory=lambda: frozenset(Color))
    situacion: Situacion = Situacion.TODAS
    tolerancia_mm: float = 0.0
    # Son del dibujo y no de las opciones: las guarda el proyecto, no la configuración.
    capas_ocultas: frozenset[str] = field(default=frozenset(), metadata={"guardar": False})

    def __post_init__(self) -> None:
        if self.longitud_min_mm < 0 or self.tolerancia_mm < 0:
            raise ValueError(M_("La longitud mínima y la tolerancia no pueden ser negativas."))
        if not 0 <= self.contraste_min <= 100:
            raise ValueError(M_("El contraste mínimo debe estar entre 0 y 100."))
        minimo, maximo = self.grosor_min_px, self.grosor_max_px
        if minimo is not None and maximo is not None and minimo > maximo:
            raise ValueError(M_("El grosor mínimo no puede superar al máximo."))


@dataclass(frozen=True)
class Preajuste:
    """Combinación con nombre de opciones de preproceso y de filtro."""

    nombre: str
    preproceso: OpcionesPreproceso
    filtro: OpcionesFiltro


PREAJUSTES: dict[str, Preajuste] = {
    p.nombre: p
    for p in (
        Preajuste(N_("Dibujo de líneas"), OpcionesPreproceso(), OpcionesFiltro()),
        Preajuste(
            N_("Diagrama o esquema"),
            OpcionesPreproceso(suavizado_px=0),
            OpcionesFiltro(longitud_min_mm=2.0, contraste_min=20.0, tolerancia_mm=0.5),
        ),
        Preajuste(
            N_("Mapa"),
            OpcionesPreproceso(umbral=Umbral.ADAPTATIVO),
            OpcionesFiltro(
                modo=ModoDeteccion.BORDES, longitud_min_mm=5.0, contraste_min=15.0, tolerancia_mm=0.5
            ),
        ),
        Preajuste(
            N_("Fotografía"),
            OpcionesPreproceso(suavizado_px=5),
            OpcionesFiltro(
                modo=ModoDeteccion.BORDES_CANNY,
                longitud_min_mm=10.0,
                contraste_min=25.0,
                tolerancia_mm=1.0,
            ),
        ),
    )
}


def _sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def buscar_preajuste(texto: str) -> Preajuste:
    """Preajuste cuyo nombre empieza por el texto, sin distinguir tildes ni mayúsculas."""
    buscado = _sin_tildes(texto.strip())
    encontrados = [
        p for n, p in PREAJUSTES.items() if buscado and _sin_tildes(n).startswith(buscado)
    ]
    if len(encontrados) != 1:
        nombres = ", ".join(f"«{n}»" for n in PREAJUSTES)
        raise ValueError(M_(
            "Preajuste no válido: «{texto}». Use uno de: {nombres}.",
            texto=texto, nombres=nombres))
    return encontrados[0]


def motivo_descarte(
    linea: Linea,
    opciones: OpcionesFiltro,
    escala: float,
    manuales: dict[str, bool] | None = None,
) -> str | None:
    """Frase que explica por qué se descarta la línea, o None si se conserva.

    `escala` son los mm de papel por píxel de la imagen.
    """
    manual = (manuales or {}).get(linea.identificador)
    if manual is not None:
        return None if manual else M_("Desactivada a mano")
    if linea.capa in opciones.capas_ocultas:
        return M_("Capa oculta")
    if linea.longitud_px * escala < opciones.longitud_min_mm:
        return M_("Más corta de {minimo:g} mm", minimo=opciones.longitud_min_mm)
    if opciones.grosor_min_px is not None and linea.grosor_px < opciones.grosor_min_px:
        return M_("Más fina de {minimo:g} px", minimo=opciones.grosor_min_px)
    if opciones.grosor_max_px is not None and linea.grosor_px > opciones.grosor_max_px:
        return M_("Más gruesa de {maximo:g} px", maximo=opciones.grosor_max_px)
    if linea.contraste < opciones.contraste_min:
        return M_("Contraste menor de {minimo:g}", minimo=opciones.contraste_min)
    if linea.orientacion not in opciones.orientaciones:
        return M_("Orientación {orientacion} excluida", orientacion=M_(linea.orientacion.value))
    if linea.color not in opciones.colores:
        return M_("Color {color} excluido", color=M_(linea.color.value))
    if opciones.situacion is Situacion.EXTERIORES and not linea.exterior:
        return M_("Línea interior")
    if opciones.situacion is Situacion.INTERIORES and linea.exterior:
        return M_("Contorno exterior")
    return None


def filtrar(
    lineas: list[Linea],
    opciones: OpcionesFiltro,
    escala: float,
    manuales: dict[str, bool] | None = None,
) -> list[Linea]:
    """Líneas que se conservan, en el mismo orden y simplificadas si se pide."""
    if escala <= 0:
        raise ValueError(M_("La escala debe ser positiva."))
    conservadas = [
        linea for linea in lineas if motivo_descarte(linea, opciones, escala, manuales) is None
    ]
    if opciones.tolerancia_mm == 0:
        return conservadas
    tolerancia_px = opciones.tolerancia_mm / escala
    return [_simplificar(linea, tolerancia_px) for linea in conservadas]


def _simplificar(linea: Linea, tolerancia_px: float) -> Linea:
    """Douglas-Peucker; conserva identificador y atributos medidos."""
    puntos = np.array(linea.puntos, np.int32).reshape(-1, 1, 2)
    simples = cv2.approxPolyDP(puntos, tolerancia_px, linea.cerrada).reshape(-1, 2)
    if len(simples) < 2:
        return linea
    return replace(linea, puntos=tuple(map(tuple, simples.tolist())))
