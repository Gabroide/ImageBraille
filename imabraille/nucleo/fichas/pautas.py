"""Pautas en blanco: ejes vacíos, cuadrícula de puntos y puntos para unir.

Las figuras incompletas son proyectos con elementos ocultos, y el espacio de respuesta, las líneas
en blanco del ejercicio.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import Enum
from itertools import combinations, pairwise

import numpy as np

from imabraille.i18n import M_, N_, Contenido, unir
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.claves_graficas import (
    DISTANCIA_LETRAS_MM, ClaveGrafica, ClavesDibujadas, dibujar_claves, letras,
)
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.funciones.definicion import DatosVentana
from imabraille.nucleo.funciones.descripcion import describir_decimal, describir_valor
from imabraille.nucleo.funciones.ejes import CADA_LARGA, dibujar_ejes
from imabraille.nucleo.funciones.expresiones import leer_numero
from imabraille.nucleo.funciones.grafica import OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Grafica
from imabraille.nucleo.funciones.operaciones import ErrorExpresion
from imabraille.nucleo.funciones.paginas import frases_lectura as leer_grafica
from imabraille.nucleo.funciones.separacion import cerca
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos
from imabraille.nucleo.funciones.ventana import Escala, Ventana
from imabraille.nucleo.geometria.elementos import Lineal, Punto, TipoLinea
from imabraille.nucleo.geometria.exactos import a_valor
from imabraille.nucleo.geometria.figura import Figura, FiguraTactil, dibujar_figura
from imabraille.nucleo.geometria.informe import frases_lectura as leer_figura
from imabraille.nucleo.geometria.lectura import mismo_punto
from imabraille.nucleo.geometria.textos import texto
from imabraille.nucleo.legibilidad.origen import Registro, combinar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

from .errores import ErrorFicha

PASO_CUADRICULA = 4  # puntos de la malla de uno al siguiente
FILAS_LIBRES = 5  # arriba, para el número del ejercicio
SEPARACION_NUMERO = 4  # puntos libres, más o menos, entre un punto para unir y su número
TEXTOS = {
    "cuadricula": N_("Cuadrícula con un punto cada {mm} milímetros."),
    "unir": N_("Una los puntos en el orden de sus números."),
    "unir_lista": N_("Una los puntos en este orden:"),
    "cerrar": N_("Una también el último con el primero."),
}
_VENTANA = DatosVentana("-5", "5", "-5", "5", "", "")


class TipoPauta(Enum):
    """Qué se dibuja para que el alumno trabaje encima."""

    EJES = N_("ejes vacíos")
    CUADRICULA = N_("cuadrícula de puntos")
    UNIR = N_("puntos para unir")


@dataclass(frozen=True)
class Pauta:
    """Cada tipo usa lo suyo: `ventana`, los ejes vacíos; `puntos` y `cerrada`, los de unir.

    `ejes` los añade a la cuadrícula o a los puntos, que se escriben con sus coordenadas.
    """

    tipo: TipoPauta
    ventana: DatosVentana = _VENTANA
    ejes: bool = False
    puntos: tuple[tuple[str, str], ...] = ()
    cerrada: bool = False

    def __post_init__(self) -> None:
        if self.tipo is not TipoPauta.UNIR:
            return
        minimo = 3 if self.cerrada else 2
        if len(self.puntos) < minimo:
            raise ErrorFicha(M_("Escriba al menos {minimo} puntos para unir.", minimo=minimo))
        puntos = self.leer_puntos()
        for (i, uno), (j, otro) in combinations(enumerate(puntos, 1), 2):
            if mismo_punto(uno, otro):
                raise ErrorFicha(M_("Los puntos {i} y {j} están en el mismo sitio.", i=i, j=j))

    def leer_puntos(self) -> tuple[Punto, ...]:
        """Los que se unen, en orden. Lanza `ErrorFicha`."""
        puntos = []
        for numero, coordenadas in enumerate(self.puntos, 1):
            try:
                puntos.append(Punto(*map(leer_numero, coordenadas)))
            except (ErrorExpresion, ValueError, OverflowError) as error:
                raise ErrorFicha(M_("Punto {n}: {error}.", n=numero, error=error)) from error
        return tuple(puntos)


def dibujar_pauta(
    pauta: Pauta, pagina: Pagina, tabla: Tabla, solucionario: bool
) -> tuple[Sequence[str], PaginaGrafica]:
    """Lo que hace falta para leerla y su página. Solo los puntos para unir tienen solución.

    Lanza `ErrorFicha` u otro `ValueError` si no cabe y `ErrorTraduccion` si falta su braille.
    """
    idioma = contenido_de(tabla)
    if pauta.tipo is TipoPauta.EJES:
        grafica = dibujar(
            Grafica((), parcial=True), (), pauta.ventana.construir(pagina), OpcionesGrafica(),
            pagina)
        return leer_grafica(grafica, idioma), PaginaGrafica(grafica.malla, origen=grafica.origen)
    if pauta.tipo is TipoPauta.CUADRICULA:
        return _cuadricula(pagina, pauta.ejes, idioma)
    return _unir(pauta, pagina, tabla, solucionario)


def _cuadricula(
    pagina: Pagina, con_ejes: bool, idioma: Contenido
) -> tuple[Sequence[str], PaginaGrafica]:
    """Centrada. Con ejes, cada punto está en un cruce de dos marcas y mide 1 unidad."""
    malla, registro = MallaPuntos(pagina), Registro()
    mm = PASO_CUADRICULA * pagina.distancia_mm
    frases = [idioma.t(TEXTOS["cuadricula"]).format(mm=describir_decimal(mm, idioma))]
    fila = FILAS_LIBRES + (malla.filas - 1 - FILAS_LIBRES) % PASO_CUADRICULA // 2
    columna = (malla.columnas - 1) % PASO_CUADRICULA // 2
    if con_ejes:
        escala = _escala_cuadricula(pagina)
        fila, columna = escala.a_punto(0, 0, malla)
        registro.ejes(dibujar_ejes(malla, escala, registro.vectores))
        frases += [
            texto("unidad", idioma, mm=describir_decimal(mm, idioma)),
            texto("ejes", idioma, paso=1, larga=CADA_LARGA)]
    ocupado, puestos = malla.matriz.copy(), []
    for f in range(fila % PASO_CUADRICULA, malla.filas, PASO_CUADRICULA):
        for c in range(columna % PASO_CUADRICULA, malla.columnas, PASO_CUADRICULA):
            if f >= FILAS_LIBRES and not cerca(ocupado, (f, c), 1):
                malla.poner(f, c)
                puestos.append((f, c))
                registro.vectores.suelto(malla.punto_a_mm(f, c))
    registro.marca(puestos)
    return frases, PaginaGrafica(malla, origen=registro.mapa(malla))


def _escala_cuadricula(pagina: Pagina) -> Escala:
    """Ventana con el origen cerca del centro y las unidades en puntos de la malla."""
    hoja = Escala(Ventana(0, 1, 0, 1, 1, 1), pagina)  # sus puntos no dependen de la ventana
    ancho, alto = (n / PASO_CUADRICULA for n in (hoja.puntos_x, hoja.puntos_y))
    izquierda, arriba = ancho // 2, alto // 2
    return Escala(Ventana(-izquierda, ancho - izquierda, arriba - alto, arriba, 1, 1), pagina)


def _unir(
    pauta: Pauta, pagina: Pagina, tabla: Tabla, solucionario: bool
) -> tuple[Sequence[str], PaginaGrafica]:
    """Los números se colocan donde caben con las líneas, para que estén igual en las dos versiones."""
    puntos, idioma = pauta.leer_puntos(), contenido_de(tabla)
    recorrido = (*puntos, puntos[0]) if pauta.cerrada else puntos
    lineas = tuple(Lineal(TipoLinea.SEGMENTO, a, b) for a, b in pairwise(recorrido))
    # Sin números, el orden se da con las coordenadas, que no se entienden sin ejes.
    con_numeros = pagina.distancia_mm == DISTANCIA_LETRAS_MM
    con_ejes = pauta.ejes or not con_numeros
    completa = dibujar_figura(Figura((*puntos, *lineas), con_ejes), pagina)
    lugares = _lugares(puntos, completa)
    dibujo = completa if solucionario else dibujar_figura(
        Figura(puntos, con_ejes, ocultos=lineas), pagina)
    malla, origen = dibujo.malla, dibujo.origen
    if con_numeros:
        frases = [idioma.t(TEXTOS["unir"])]
        claves = _numeros(lugares, completa.malla, tabla)
        registro = Registro("numero-")
        registro.claves(claves)
        malla = malla.con_puntos([
            *map(tuple, np.argwhere(malla.matriz).tolist()), *(p for g in claves.puntos for p in g)])
        origen = combinar(malla, origen, registro.mapa(malla))
    else:
        frases = [idioma.t(TEXTOS["unir_lista"])]
        for numero, punto in enumerate(puntos, 1):
            x, y = (describir_valor(a_valor(v), idioma) for v in punto.xy)
            frases.append(f"{numero}: {texto('coordenadas', idioma, x=x, y=y)}")
    if pauta.cerrada:
        frases.append(idioma.t(TEXTOS["cerrar"]))
    frases += leer_figura(dibujo, idioma, con_escala=con_ejes)
    return frases, PaginaGrafica(malla, origen=origen)


def _lugares(puntos: Sequence[Punto], dibujo: FiguraTactil) -> list[tuple[int, int]]:
    """Fila y columna de cada punto. Lanza `ErrorFicha` si dos símbolos no caben."""
    lugares = [dibujo.escala.a_punto(float(p.x), float(p.y), dibujo.malla) for p in puntos]
    minimo = 2 * JuegoSimbolos().incluido.radio + 1
    for (i, uno), (j, otro) in combinations(enumerate(lugares, 1), 2):
        if max(abs(a - b) for a, b in zip(uno, otro)) <= minimo:
            raise ErrorFicha(M_(
                "Los puntos {i} y {j} quedan demasiado juntos en el papel. Sepárelos o quite los "
                "más alejados.", i=i, j=j))
    return lugares


def _numeros(
    lugares: Sequence[tuple[int, int]], malla: MallaPuntos, tabla: Tabla
) -> ClavesDibujadas:
    """El de cada punto, hacia fuera del dibujo. Lanza `ErrorFicha` si alguno no cabe."""
    centro, claves = np.mean(lugares, axis=0), []
    for numero, lugar in enumerate(lugares, 1):
        hacia = np.array(lugar) - centro
        largo = np.hypot(*hacia)
        hacia = hacia / largo if largo else np.array([-1.0, 0.0])
        ancho = letras(str(numero), tabla).shape[1]
        aparte = np.array(lugar) + hacia * (SEPARACION_NUMERO, SEPARACION_NUMERO + ancho / 2)
        fila, columna = np.clip(
            np.rint(aparte), 0, (malla.filas - 1, malla.columnas - 1)).astype(int).tolist()
        claves.append(ClaveGrafica(str(numero), fila, columna))
    dibujadas = dibujar_claves(malla, claves, tabla)
    if dibujadas.avisos:
        raise ErrorFicha(unir(dibujadas.avisos))
    return dibujadas
