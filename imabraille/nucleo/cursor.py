"""Cursor del editor de puntos: textos de los anuncios y saltos por la malla.

Filas y columnas se cuentan desde 0 en el código y desde 1 en los textos.
"""

from collections.abc import Sequence

import numpy as np

from imabraille.i18n import CASTELLANO, M_, Contenido

Punto = tuple[int, int]


def lista_lineas(numeros: Sequence[int], idioma: Contenido = CASTELLANO) -> str:
    """«línea 12», «líneas 3 y 5», «líneas 1, 4 y 7»; vacío si no hay ninguna."""
    ordenados = [str(n) for n in sorted(numeros)]
    if not ordenados:
        return ""
    if len(ordenados) == 1:
        return idioma.t("línea {numero}").format(numero=ordenados[0])
    return idioma.t("líneas {numeros} y {ultimo}").format(
        numeros=", ".join(ordenados[:-1]), ultimo=ordenados[-1])


def anuncio_posicion(
    fila: int, columna: int, hay_punto: bool, lineas: Sequence[int] = (), anadido: bool = False,
    breve: bool = False, idioma: Contenido = CASTELLANO,
) -> str:
    """«Fila 20, columna 15, punto, línea 12» con fila y columna contadas desde 1.

    En breve, «20, 15, punto».
    """
    que = idioma.t("punto") if hay_punto else idioma.t("vacío")
    if breve:
        return f"{fila + 1}, {columna + 1}, {que}"
    if hay_punto and anadido:
        que = idioma.t("punto añadido a mano")
    elif hay_punto and lineas:
        que += f", {lista_lineas(lineas, idioma)}"
    return idioma.t("Fila {fila}, columna {columna}, {que}").format(
        fila=fila + 1, columna=columna + 1, que=que)


def anuncio_cambio(antes: int, despues: int, idioma: Contenido = CASTELLANO) -> str:
    """Cuántos puntos cambió una acción, a partir del total antes y después."""
    diferencia = despues - antes
    if diferencia == 0:
        return idioma.t("Ningún punto cambiado")
    n = abs(diferencia)
    if diferencia > 0:
        return idioma.nt("{n} punto añadido", "{n} puntos añadidos", n).format(n=n)
    return idioma.nt("{n} punto borrado", "{n} puntos borrados", n).format(n=n)


def anuncio_seleccion(
    matriz: np.ndarray, ancla: Punto, cursor: Punto, idioma: Contenido = CASTELLANO
) -> str:
    """«Selección de 3 filas por 4 columnas, 5 puntos»."""
    f0, f1 = sorted((ancla[0], cursor[0]))
    c0, c1 = sorted((ancla[1], cursor[1]))
    puntos = int(np.count_nonzero(matriz[f0:f1 + 1, c0:c1 + 1]))
    filas, columnas = f1 - f0 + 1, c1 - c0 + 1
    return idioma.t("Selección de {filas} por {columnas}, {puntos}").format(
        filas=idioma.nt("{n} fila", "{n} filas", filas).format(n=filas),
        columnas=idioma.nt("{n} columna", "{n} columnas", columnas).format(n=columnas),
        puntos=idioma.nt("{n} punto", "{n} puntos", puntos).format(n=puntos))


def siguiente_punto(matriz: np.ndarray, fila: int, columna: int, df: int, dc: int) -> Punto | None:
    """Siguiente punto en la dirección dada, sin contar el de partida.

    En horizontal sigue la fila y, al acabarla, las filas siguientes (orden de
    lectura); en vertical sigue la columna y después las columnas siguientes.
    None si no hay más puntos en esa dirección.
    """
    if (df == 0) == (dc == 0):
        raise ValueError(M_("La dirección debe ser horizontal o vertical"))
    vertical = df != 0
    orden = matriz.T if vertical else matriz
    linea, posicion = (columna, fila) if vertical else (fila, columna)
    paso = df if vertical else dc
    planos = np.flatnonzero(orden)
    actual = linea * orden.shape[1] + posicion
    if paso > 0:
        candidatos = planos[planos > actual]
        elegido = candidatos[0] if candidatos.size else None
    else:
        candidatos = planos[planos < actual]
        elegido = candidatos[-1] if candidatos.size else None
    if elegido is None:
        return None
    linea, posicion = divmod(int(elegido), orden.shape[1])
    return (posicion, linea) if vertical else (linea, posicion)


def entorno_3x3(
    matriz: np.ndarray, fila: int, columna: int, idioma: Contenido = CASTELLANO
) -> str:
    """Lee las tres filas alrededor del cursor, de izquierda a derecha.

    «Arriba: punto, vacío, fuera. Centro: …. Abajo: …». «fuera» es fuera de la malla.
    """
    filas, columnas = matriz.shape
    textos = []
    for plantilla, f in (
        (idioma.t("Arriba: {celdas}"), fila - 1), (idioma.t("Centro: {celdas}"), fila),
        (idioma.t("Abajo: {celdas}"), fila + 1),
    ):
        celdas = []
        for c in (columna - 1, columna, columna + 1):
            if not (0 <= f < filas and 0 <= c < columnas):
                celdas.append(idioma.t("fuera"))
            else:
                celdas.append(idioma.t("punto") if matriz[f, c] else idioma.t("vacío"))
        textos.append(plantilla.format(celdas=", ".join(celdas)))
    return ". ".join(textos) + "."
