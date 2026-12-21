"""Ajustes de apariencia, paletas de los temas y contraste WCAG."""

import re
from dataclasses import dataclass, replace
from enum import Enum

import numpy as np

from imabraille.i18n import M_, N_
from imabraille.nucleo.preproceso import fondo_oscuro

LETRA_MIN, LETRA_MAX, PASO_LETRA = 100, 300, 25
GROSOR_MIN, GROSOR_MAX = 2, 8
PUNTO_MIN, PUNTO_MAX, PASO_PUNTO = 50, 150, 25
# Cadena vacía: la letra del sistema.
TIPOS_LETRA = ("", "Atkinson Hyperlegible", "Verdana", "Tahoma")
CONTRASTE_TEXTO, CONTRASTE_GRAFICO = 4.5, 3.0

COLORES = {
    N_("negro"): "#000000", N_("blanco"): "#FFFFFF", N_("gris"): "#767676", N_("gris claro"): "#D0D0D0",
    N_("amarillo"): "#FFFF00", N_("amarillo oscuro"): "#8A6D00", N_("naranja"): "#FF9800",
    N_("rojo"): "#FF0000", N_("rojo oscuro"): "#8B0000", N_("rosa"): "#FF80AB", N_("morado"): "#7B1FA2",
    N_("azul"): "#0B57D0", N_("azul oscuro"): "#00205B", N_("azul claro"): "#82B1FF", N_("turquesa"): "#00FFFF",
    N_("verde"): "#00C853", N_("verde oscuro"): "#00600F",
}


class Tema(Enum):
    """Colores generales de la interfaz."""

    SISTEMA = N_("sistema")
    CLARO = N_("claro")
    OSCURO = N_("oscuro")
    AMARILLO_NEGRO = N_("alto contraste (negro y amarillo)")
    BLANCO_NEGRO = N_("alto contraste (blanco y negro)")


class EstiloFoco(Enum):
    """Trazo del indicador de foco."""

    CONTINUO = N_("continuo")
    DISCONTINUO = N_("discontinuo")


@dataclass(frozen=True)
class Paleta:
    """Colores «#RRGGBB» con los que se dibuja la interfaz."""

    fondo: str
    texto: str
    foco: str
    puntos: str
    cursor: str
    seleccion: str
    resaltado: str


# El tema del sistema no está aquí: sus colores los da Windows.
PALETAS = {
    Tema.CLARO: Paleta("#FFFFFF", "#1A1A1A", "#0B57D0", "#000000", "#B3261E", "#0B57D0", "#7B1FA2"),
    Tema.OSCURO: Paleta("#1E1E1E", "#F0F0F0", "#FFD54F", "#FFFFFF", "#FFD54F", "#80CBC4", "#82B1FF"),
    Tema.AMARILLO_NEGRO: Paleta(
        "#000000", "#FFFF00", "#FFFFFF", "#FFFF00", "#FFFFFF", "#00FFFF", "#FFFFFF"),
    Tema.BLANCO_NEGRO: Paleta(
        "#000000", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF"),
}


@dataclass(frozen=True)
class Apariencia:
    """Ajustes del menú Accesibilidad. Un color None es el del tema (o el original, en la imagen)."""

    tema: Tema = Tema.SISTEMA
    letra_pct: int = LETRA_MIN
    tipo_letra: str = ""
    foco_grosor: int = 3
    foco_estilo: EstiloFoco = EstiloFoco.CONTINUO
    foco_color: str | None = None
    punto_pct: int = 100
    puntos_color: str | None = None
    imagen_color: str | None = None
    cursor_color: str | None = None
    seleccion_color: str | None = None
    imagen_opacidad: int = 100
    anuncios_breves: bool = False

    def __post_init__(self) -> None:
        if self.letra_pct not in range(LETRA_MIN, LETRA_MAX + 1, PASO_LETRA):
            raise ValueError(M_("El tamaño de letra debe ir de 100 % a 300 % en pasos de 25."))
        if self.tipo_letra not in TIPOS_LETRA:
            raise ValueError(M_("El tipo de letra no está entre los disponibles."))
        if not GROSOR_MIN <= self.foco_grosor <= GROSOR_MAX:
            raise ValueError(M_("El grosor del foco debe estar entre 2 y 8 píxeles."))
        if self.punto_pct not in range(PUNTO_MIN, PUNTO_MAX + 1, PASO_PUNTO):
            raise ValueError(M_("El tamaño del punto debe ir de 50 % a 150 % en pasos de 25."))
        if not 0 <= self.imagen_opacidad <= 100:
            raise ValueError(M_("La opacidad de la imagen debe estar entre 0 y 100."))
        for color in (
            self.foco_color, self.puntos_color, self.imagen_color, self.cursor_color, self.seleccion_color
        ):
            if color is not None and not re.fullmatch(r"#[0-9A-F]{6}", color):
                raise ValueError(M_("Los colores deben tener la forma #RRGGBB."))

    def con_letra(self, pasos: int) -> "Apariencia":
        """Letra más grande o más pequeña, sin salir de los límites."""
        letra = self.letra_pct + pasos * PASO_LETRA
        return replace(self, letra_pct=min(LETRA_MAX, max(LETRA_MIN, letra)))

    def paleta(self, sistema: Paleta, contraste_alto: bool) -> Paleta:
        """Colores definitivos. Con el contraste alto de Windows solo valen los del sistema."""
        if contraste_alto:
            return sistema
        base = PALETAS.get(self.tema, sistema)
        return replace(
            base,
            foco=self.foco_color or base.foco,
            puntos=self.puntos_color or base.puntos,
            cursor=self.cursor_color or base.cursor,
            seleccion=self.seleccion_color or base.seleccion,
        )


def rgb(color: str) -> tuple[int, int, int]:
    """Componentes de 0 a 255 de «#RRGGBB»."""
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def contraste(color: str, otro: str) -> float:
    """Relación de contraste WCAG entre dos colores, de 1 a 21."""
    claro, oscuro = sorted((_luminancia(color), _luminancia(otro)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def _luminancia(color: str) -> float:
    lineales = [
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        for v in (c / 255 for c in rgb(color))
    ]
    return 0.2126 * lineales[0] + 0.7152 * lineales[1] + 0.0722 * lineales[2]


def avisos_contraste(paleta: Paleta) -> list[str]:
    """Una frase por cada color que no llega al contraste mínimo con el fondo."""
    medidas = (
        (N_("Contraste del texto insuficiente: {valor} a 1. El mínimo es {minimo} a 1."),
         paleta.texto, CONTRASTE_TEXTO),
        (N_("Contraste del foco insuficiente: {valor} a 1. El mínimo es {minimo} a 1."),
         paleta.foco, CONTRASTE_GRAFICO),
        (N_("Contraste de los puntos insuficiente: {valor} a 1. El mínimo es {minimo} a 1."),
         paleta.puntos, CONTRASTE_GRAFICO),
        (N_("Contraste del cursor insuficiente: {valor} a 1. El mínimo es {minimo} a 1."),
         paleta.cursor, CONTRASTE_GRAFICO),
        (N_("Contraste de la selección insuficiente: {valor} a 1. El mínimo es {minimo} a 1."),
         paleta.seleccion, CONTRASTE_GRAFICO),
    )
    avisos = []
    for aviso, color, minimo in medidas:
        valor = contraste(color, paleta.fondo)
        if valor < minimo:
            # Se trunca: redondeado podría parecer que llega al mínimo.
            texto = f"{int(valor * 10) / 10:.1f}".replace(".", ",")
            avisos.append(M_(aviso, valor=texto, minimo=f"{minimo:g}".replace(".", ",")))
    return avisos


def imagen_de_fondo(imagen: np.ndarray, color: str | None, fondo: str, opacidad: int) -> np.ndarray:
    """Imagen BGR convertida a RGB, con la opacidad dada sobre el fondo.

    Si hay color, los trazos se pintan con él y el papel queda del color del fondo.
    """
    rgb_imagen = imagen[:, :, ::-1]
    papel = np.array(rgb(fondo), dtype=np.float32)
    if color is None:
        if opacidad == 100:
            return np.ascontiguousarray(rgb_imagen)
        mezcla = papel + (rgb_imagen - papel) * (opacidad / 100)
    else:
        gris = rgb_imagen @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
        trazo = gris / 255 if fondo_oscuro(gris) else 1 - gris / 255
        tinta = np.array(rgb(color), dtype=np.float32)
        mezcla = papel + (tinta - papel) * (trazo * (opacidad / 100))[:, :, None]
    return np.clip(np.rint(mezcla), 0, 255).astype(np.uint8)
