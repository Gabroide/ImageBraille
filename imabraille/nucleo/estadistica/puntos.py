"""Dibujo de los gráficos con un símbolo por dato: líneas y dispersión."""

from collections.abc import Sequence
from itertools import combinations

import cv2
import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.funciones.ejes import EJE_X, EJE_Y
from imabraille.nucleo.funciones.estilos import PATRONES, aplicar_patron, zona_de_cruces
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.funciones.separacion import avisos_curvas
from imabraille.nucleo.funciones.simbolos import JuegoSimbolos, Posicion, colocar
from imabraille.nucleo.funciones.ventana import MARGEN
from imabraille.nucleo.rotulos.claves import clave
from imabraille.nucleo.vectorial import TipoSimbolo, TipoTrazo

from .barras import ENTRE_BARRAS, disponibles
from .datos import Datos
from .lienzo import INICIO, Lienzo, NoDibujable, con_holgura, eje_numerico

# Estilo de cada serie, por su orden.
ESTILOS = tuple(Estilo)
# Desde el último dato de una línea hasta el centro de su clave.
HASTA_CLAVE = 3


def dibujar_lineas(lienzo: Lienzo, datos: Datos, enteros: bool) -> None:
    """Una línea por serie, con un símbolo en cada dato y una clave bajo cada categoría.

    Con varias series, la clave de cada una va a la derecha de su último dato.
    """
    malla = lienzo.malla
    cuantas, varias = len(datos.categorias), len(datos.series) > 1
    if cuantas < 2:
        raise NoDibujable(M_("Un gráfico de líneas necesita 2 categorías o más."))
    simbolo = JuegoSimbolos().incluido
    ancho_clave = lienzo.ancho_clave(cuantas)
    # La clave de la línea y la de la última categoría no deben salirse de la hoja.
    libres = disponibles(malla.columnas) - (2 if varias else 0)
    paso = (libres - 1) // (cuantas - 1)
    minimo = max(2 * simbolo.radio + 1, ancho_clave) + ENTRE_BARRAS
    if paso < minimo:
        raise NoDibujable(M_(
            "Hay demasiadas categorías para la página: {cuantas}. Caben {caben}: "
            "agrupe categorías o use un papel mayor.",
            cuantas=cuantas, caben=(libres - 1) // minimo + 1))
    eje = eje_numerico(
        "y", *con_holgura([v for s in datos.series for v in s.valores]), lienzo.abajo, MARGEN,
        enteros)
    columnas = [MARGEN + INICIO + i * paso for i in range(cuantas)]
    cruce = eje.lugar(eje.cruce)
    ejes = {
        EJE_Y: lienzo.eje_de_valores(eje, MARGEN, cruce),
        EJE_X: lienzo.eje(
            True, cruce, MARGEN, malla.columnas - 1, [(c, False) for c in columnas])}
    lugares = [
        [(eje.lugar(v), c) for v, c in zip(serie.valores, columnas)] for serie in datos.series]
    recorridos = _lineas(lienzo, lugares, simbolo.radio + simbolo.margen)
    nombres = [
        M_("la línea {clave}", clave=clave(cuantas + i)) if varias else M_("la línea")
        for i in range(len(lugares))]
    lienzo.avisos += avisos_curvas(
        {}, dict(zip(nombres, recorridos)) | ejes, malla.filas, malla.columnas)
    _simbolos(lienzo, lugares)
    claves = [(malla.filas - 2, c) for c in columnas]
    if varias:
        claves += [(suyos[-1][0], suyos[-1][1] + HASTA_CLAVE) for suyos in lugares]
    lienzo.poner_claves(claves)


def _lineas(
    lienzo: Lienzo, lugares: Sequence[Sequence[Posicion]], tapado: int
) -> list[list[Posicion]]:
    """Dibuja cada serie con su estilo, sin huecos en los cruces. Devuelve sus recorridos."""
    malla = lienzo.malla
    cruces = [p for uno, otro in combinations(lugares, 2) for p in _cruces(uno, otro)]
    continuo = zona_de_cruces(cruces, tapado, malla.filas, malla.columnas)
    recorridos = []
    for suyos, estilo in zip(lugares, ESTILOS):
        recorrido = [suyos[0]]
        for inicio, fin in zip(suyos, suyos[1:]):
            recorrido += segmento(inicio, fin)[1:]
        lienzo.polilineas.append(lienzo.a_mm(suyos))
        lienzo.poner(aplicar_patron(recorrido, PATRONES[estilo], continuo))
        lienzo.apuntar_linea(recorrido)
        lienzo.registro.vectores.curva(
            lienzo.polilineas[-1], recorrido, TipoTrazo[estilo.name], continuo,
            lienzo.pagina.distancia_mm)
        recorridos.append(recorrido)
    return recorridos


def _cruces(uno: Sequence[Posicion], otro: Sequence[Posicion]) -> list[Posicion]:
    """Puntos donde se cortan dos líneas con los datos en las mismas columnas."""
    diferencias = [a[0] - b[0] for a, b in zip(uno, otro)]
    cruces = [p for p, d in zip(uno, diferencias) if d == 0]
    for i, (d0, d1) in enumerate(zip(diferencias, diferencias[1:])):
        if d0 * d1 < 0:
            parte = d0 / (d0 - d1)
            cruces.append(tuple(
                round(a + parte * (b - a)) for a, b in zip(uno[i], uno[i + 1])))
    return cruces


def _simbolos(lienzo: Lienzo, lugares: Sequence[Sequence[Posicion]]) -> None:
    """Un símbolo por dato. Si dos no caben, se queda el de la primera serie."""
    simbolo = JuegoSimbolos().incluido
    tapados = 0
    for fila, columna in (p for suyos in lugares for p in suyos):
        cerca = any(
            c == columna and abs(f - fila) <= 2 * simbolo.radio + 1 for f, c in lienzo.simbolos)
        if cerca:
            tapados += 1
            continue
        colocar(lienzo.malla, simbolo, fila, columna)
        lienzo.simbolos.append((fila, columna))
        lienzo.registro.simbolo(
            fila, columna, simbolo.radio, lienzo.malla.punto_a_mm(fila, columna),
            TipoSimbolo.INCLUIDO)
    if tapados:
        lienzo.avisos.append(M_(
            "Datos sin símbolo, por coincidir con el de otra serie o estar junto a él: {cuantos}.",
            cuantos=tapados))


def dibujar_dispersion(lienzo: Lienzo, datos: Datos) -> None:
    """Un aspa por dato, con la primera columna en el eje x."""
    if datos.abscisas is None or not datos.series:
        raise NoDibujable(M_("La dispersión necesita dos columnas de números: x e y."))
    malla = lienzo.malla
    valores = datos.series[0].valores
    eje_x = eje_numerico("x", *con_holgura(datos.abscisas), MARGEN, malla.columnas - 1 - MARGEN)
    eje_y = eje_numerico("y", *con_holgura(valores), malla.filas - 1 - MARGEN, MARGEN)
    fila_x, columna_y = eje_y.lugar(eje_y.cruce), eje_x.lugar(eje_x.cruce)
    lienzo.eje_de_valores(eje_x, fila_x, columna_y)
    lienzo.eje_de_valores(eje_y, columna_y, fila_x)
    lugares = [(eje_y.lugar(y), eje_x.lugar(x)) for x, y in zip(datos.abscisas, valores)]
    simbolo = JuegoSimbolos().notable
    for lugar in lugares:
        colocar(malla, simbolo, *lugar)
    # Otra vez, porque el margen de cada aspa ha borrado parte de las vecinas.
    for fila, columna in lugares:
        lienzo.poner(
            (fila - simbolo.radio + int(f), columna - simbolo.radio + int(c))
            for f, c in np.argwhere(simbolo.matriz))
        lienzo.registro.simbolo(
            fila, columna, simbolo.radio, malla.punto_a_mm(fila, columna), TipoSimbolo.NOTABLE)
    lienzo.simbolos += lugares
    juntos = _solapados(lugares, 2 * simbolo.radio + 1, malla.filas, malla.columnas)
    if juntos:
        lienzo.avisos.append(M_(
            "Datos cuyas aspas se tocan o se solapan, y no se distinguen bien: {cuantos}.",
            cuantos=juntos))


def _solapados(lugares: Sequence[Posicion], alcance: int, filas: int, columnas: int) -> int:
    """Cuántos datos tienen otro a `alcance` puntos o menos."""
    cuenta = np.zeros((filas, columnas), np.float32)
    for lugar in lugares:
        cuenta[lugar] += 1
    lado = 2 * alcance + 1
    vecinos = cv2.boxFilter(
        cuenta, -1, (lado, lado), normalize=False, borderType=cv2.BORDER_CONSTANT)
    return sum(vecinos[lugar] > 1.5 for lugar in lugares)
