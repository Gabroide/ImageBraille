"""Composición de un gráfico para papel microcapsulado, en mm desde el primer punto de la malla.

Decide lo que se dibuja: qué queda de la geometría tras la edición a mano, dónde va cada rótulo
en braille y por dónde pasan las tramas.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from imabraille.nucleo.braille.maquetacion import maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.claves_graficas import Colocado, colocar_dibujos
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.legibilidad.origen import Clase
from imabraille.nucleo.mascara_vectorial import Mascara, Mm, Segmento, tramas_libres
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.rotulos.leyenda import frase_de
from imabraille.nucleo.vectorial import (
    ClaveVectorial, Punto, TipoSimbolo, TrazoVectorial, Vectorial, puntos_de,
)

DIAMETRO_BRAILLE_MM = 1.5
PUNTO_CELDA_MM, PASO_CELDA_MM = 2.5, 6.0
DIAMETRO_TRAMA_MM = 1.0
# Radio de cada símbolo y el que se deja en blanco debajo.
RADIO_SIMBOLO_MM = {
    TipoSimbolo.INCLUIDO: 2.0, TipoSimbolo.EXCLUIDO: 3.0, TipoSimbolo.NOTABLE: 2.0}
RADIO_BLANCO_MM = {
    TipoSimbolo.INCLUIDO: 3.5, TipoSimbolo.EXCLUIDO: 3.0, TipoSimbolo.NOTABLE: 3.5}


@dataclass(frozen=True)
class TextoBraille:
    """Texto dentro del gráfico. `mm` es el primer punto de su primera celda; `guia`, su línea."""

    mm: Mm
    mascaras: tuple[int, ...]
    tinta: str
    guia: Segmento | None = None


@dataclass(frozen=True)
class GraficoMicrocapsulado:
    """Lo que se dibuja, en el orden de sus campos.

    `tapados` son las líneas blancas que ocultan los puntos borrados, de `ancho_tapado` mm.
    `resumidos` son las claves de los rótulos que solo llevan su clave y `sin_sitio`, las que no
    están en el dibujo.
    """

    vectorial: Vectorial
    rayas: tuple[Segmento, ...]
    puntos_trama: tuple[Mm, ...]
    tapados: tuple[Segmento, ...]
    ancho_tapado: float
    textos: tuple[TextoBraille, ...]
    anadidos: tuple[Mm, ...]
    resumidos: frozenset[str]
    sin_sitio: tuple[str, ...]


@dataclass(frozen=True)
class PaginaMixta:
    """Texto con un gráfico debajo, que solo es posible en este papel.

    La página del gráfico es la misma con el margen superior aumentado en lo que ocupa el texto.
    """

    texto: PaginaTexto
    grafica: PaginaGrafica


@dataclass(frozen=True)
class HojaMixta:
    """Una `PaginaMixta` lista para dibujar. El gráfico empieza a `desde_mm` del primer punto."""

    texto: PaginaTexto
    grafico: GraficoMicrocapsulado
    desde_mm: float


def grafica_de(hoja: PaginaBraille | PaginaMixta) -> PaginaGrafica | None:
    """El gráfico de la página, si lo tiene."""
    if isinstance(hoja, PaginaMixta):
        return hoja.grafica
    return hoja if isinstance(hoja, PaginaGrafica) else None


def componer(
    pagina: PaginaGrafica, tabla: Tabla, grosor_mm: float, completos: bool
) -> GraficoMicrocapsulado:
    """El gráfico ya editado. Con `completos`, los rótulos se escriben enteros si caben.

    Lanza `ErrorTraduccion` si no se pueden pasar a braille.
    """
    malla, paso = pagina.malla, pagina.malla.pagina.distancia_mm
    actuales = puntos_de(malla)
    vectorial = pagina.origen.vectorial or _desde_malla(pagina)
    borrados, nuevos = vectorial.generados - actuales, actuales - vectorial.generados
    vectorial = vectorial.vigente(malla)
    tapados = tuple(_enlazar(borrados, paso, sueltos=True))
    anadidos = tuple((c * paso, f * paso) for f, c in sorted(nuevos))

    ancho, alto = (malla.columnas - 1) * paso, (malla.filas - 1) * paso
    ocupado = Mascara(ancho, alto)
    for trazo in vectorial.trazos:
        ocupado.linea(trazo.mm, trazo.grosor_mm or grosor_mm, trazo.cerrado)
    for simbolo in vectorial.simbolos:
        ocupado.circulo(simbolo.mm, RADIO_BLANCO_MM[simbolo.tipo], 0)
        ocupado.circulo(simbolo.mm, RADIO_SIMBOLO_MM[simbolo.tipo])
    for segmento in tapados:
        ocupado.linea(np.array(segmento), 2 * paso, valor=0)
    for lugar in (*anadidos, *vectorial.sueltos):
        ocupado.circulo(lugar, DIAMETRO_BRAILLE_MM / 2)
    nombres = {r.clave: r.texto for r in pagina.rotulos if r.clave} if completos else {}
    textos, resumidos, sin_sitio = _colocar_textos(vectorial.claves, nombres, tabla, ocupado)
    rayas, puntos_trama = tramas_libres(vectorial, ocupado, paso, (malla.filas, malla.columnas))
    return GraficoMicrocapsulado(
        vectorial, rayas, puntos_trama, tapados, 2 * paso, textos, anadidos, resumidos, sin_sitio)


def paginas_finales(
    origen: Sequence[PaginaBraille | PaginaMixta], graficos: Mapping[int, GraficoMicrocapsulado],
    pagina: Pagina, completos: bool,
) -> list[PaginaTexto | GraficoMicrocapsulado | HojaMixta]:
    """Cada página con su gráfico, por su posición en `origen`.

    Con `completos`, la leyenda se maqueta otra vez sin los rótulos que ya se leen enteros en el
    dibujo, y desaparece si solo queda su título.
    """
    sobran = _frases_escritas(origen, graficos) if completos else frozenset()
    hojas: list[PaginaTexto | GraficoMicrocapsulado | HojaMixta] = []
    repartidos = None
    for numero, hoja in enumerate(origen):
        if isinstance(hoja, PaginaGrafica):
            hojas.append(graficos[numero])
        elif isinstance(hoja, PaginaMixta):
            margen_mm = hoja.grafica.malla.pagina.margen_superior_mm
            hojas.append(
                HojaMixta(hoja.texto, graficos[numero], margen_mm - pagina.margen_superior_mm))
        elif not any(bloque.texto in sobran for bloque in hoja.bloques):
            hojas.append(hoja)
        elif hoja.bloques is not repartidos:  # las demás páginas del mismo texto ya van incluidas
            repartidos = hoja.bloques
            quedan = [bloque for bloque in hoja.bloques if bloque.texto not in sobran]
            if len(quedan) > 1:
                hojas += maquetar(quedan, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
    return hojas


def _frases_escritas(
    origen: Sequence[PaginaBraille | PaginaMixta], graficos: Mapping[int, GraficoMicrocapsulado]
) -> frozenset[str]:
    """Las de la leyenda de los rótulos que están enteros en todas las hojas en las que salen."""
    enteras: set[str] = set()
    faltan: set[str] = set()
    for numero, grafico in graficos.items():
        en_dibujo = {clave.texto for clave in grafico.vectorial.claves}
        for rotulo in grafica_de(origen[numero]).rotulos:
            if rotulo.clave in en_dibujo:
                resumido = rotulo.clave in grafico.resumidos
                (faltan if resumido else enteras).add(frase_de(rotulo))
    return frozenset(enteras - faltan)


# Edición a mano y dibujos sin geometría.
def _enlazar(puntos: frozenset[Punto], paso: float, sueltos: bool = False) -> list[Segmento]:
    """Un segmento entre cada dos puntos vecinos y, con `sueltos`, otro de largo 0 en los demás."""
    segmentos = []
    for f, c in sorted(puntos):
        aqui = (c * paso, f * paso)
        vecinos = [
            p for p in ((f, c + 1), (f + 1, c - 1), (f + 1, c), (f + 1, c + 1)) if p in puntos]
        segmentos += [(aqui, (c1 * paso, f1 * paso)) for f1, c1 in vecinos]
        solo = not any(
            (f + i, c + j) in puntos for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)
        if sueltos and solo:
            segmentos.append((aqui, aqui))
    return segmentos


def _desde_malla(pagina: PaginaGrafica) -> Vectorial:
    """Geometría de un dibujo que no la guarda, como la hoja guía: une los puntos de sus líneas.

    Lo que no es una línea queda como puntos añadidos.
    """
    lineas = [
        {p for p, elementos in pagina.origen.puntos.items() if elemento in elementos}
        for elemento in pagina.origen.elementos if elemento.clase is Clase.LINEA]
    paso = pagina.malla.pagina.distancia_mm
    trazos = tuple(
        TrazoVectorial(np.array(segmento))
        for puntos in lineas for segmento in _enlazar(frozenset(puntos), paso))
    return Vectorial(trazos, generados=frozenset().union(*lineas))


# Rótulos y claves.
def _colocar_textos(
    claves: Sequence[ClaveVectorial], nombres: dict[str, str], tabla: Tabla, ocupado: Mascara
) -> tuple[tuple[TextoBraille, ...], frozenset[str], tuple[str, ...]]:
    """Escribe cada nombre o, si no cabe, su clave. Devuelve también las claves que quedan solas y las que faltan.

    Es la misma búsqueda que la de las claves de la malla, en una de 2,5 mm.
    """
    if not claves:
        return (), frozenset(), ()
    traductor = Traductor()
    puntos = _puntos_ocupados(ocupado)
    filas, columnas = puntos.shape

    def colocar(textos: Sequence[tuple[ClaveVectorial, str]]) -> list[TextoBraille | None]:
        escritos = [tuple(traductor.a_braille(texto, tabla)) for _, texto in textos]
        pedidos = []
        for (clave, _), mascaras in zip(textos, escritos):
            largo = (len(mascaras) - 1) * PASO_CELDA_MM + PUNTO_CELDA_MM
            bloque = np.ones((3, math.ceil(largo / PUNTO_CELDA_MM - 1e-9) + 1), dtype=bool)
            columna, fila = (round(mm / PUNTO_CELDA_MM) for mm in clave.mm)
            pedidos.append(
                (bloque, (min(max(fila, 0), filas - 1), min(max(columna, 0), columnas - 1))))
        sitios = colocar_dibujos(puntos, pedidos)
        return [
            None if sitio is None else _texto(sitio, mascaras, texto, bloque.shape[1])
            for sitio, mascaras, (_, texto), (bloque, _) in zip(sitios, escritos, textos, pedidos)]

    textos = colocar([(c, nombres.get(c.texto, c.texto)) for c in claves])
    largos = [n for n, (c, t) in enumerate(zip(claves, textos)) if t is None and c.texto in nombres]
    for n, texto in zip(largos, colocar([(claves[n], claves[n].texto) for n in largos])):
        textos[n] = texto
    puestos = tuple(t for t in textos if t is not None)
    for texto in puestos:
        x, y = texto.mm
        final = x + (len(texto.mascaras) - 1) * PASO_CELDA_MM + PUNTO_CELDA_MM
        for dy in (0.0, PUNTO_CELDA_MM, 2 * PUNTO_CELDA_MM):
            ocupado.linea(np.array([(x, y + dy), (final, y + dy)]), PUNTO_CELDA_MM)
        if texto.guia is not None:
            ocupado.linea(np.array(texto.guia), DIAMETRO_TRAMA_MM)
    return (
        puestos, frozenset(claves[n].texto for n in largos),
        tuple(c.texto for c, t in zip(claves, textos) if t is None))


def _texto(
    sitio: Colocado, mascaras: tuple[int, ...], texto: str, columnas: int
) -> TextoBraille:
    """Centrado en el bloque que se le ha reservado."""
    largo = (len(mascaras) - 1) * PASO_CELDA_MM + PUNTO_CELDA_MM
    fila, columna = sitio.esquina
    x = columna * PUNTO_CELDA_MM + ((columnas - 1) * PUNTO_CELDA_MM - largo) / 2
    guia = None
    if sitio.guia:
        (f0, c0), (f1, c1) = sitio.guia[0], sitio.guia[-1]
        guia = (
            (c0 * PUNTO_CELDA_MM, f0 * PUNTO_CELDA_MM), (c1 * PUNTO_CELDA_MM, f1 * PUNTO_CELDA_MM))
    return TextoBraille((x, fila * PUNTO_CELDA_MM), mascaras, texto, guia)


def _puntos_ocupados(ocupado: Mascara) -> np.ndarray:
    """Los de una malla de 2,5 mm con algo dibujado a media distancia o menos."""
    cerca = ocupado.cerca(PUNTO_CELDA_MM / 2)
    filas, columnas = (
        np.arange(int(mm / PUNTO_CELDA_MM + 1e-9) + 1) * PUNTO_CELDA_MM
        for mm in (ocupado.alto_mm, ocupado.ancho_mm))
    return cerca[np.ix_(ocupado.a_px(filas), ocupado.a_px(columnas))]
