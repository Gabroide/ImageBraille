"""Resumen del reparto y paso de hoja en hoja en la vista previa."""

from bisect import bisect_right

from imabraille.i18n import MN_, M_, Mensaje, unir
from imabraille.nucleo.legibilidad.origen import Punto
from imabraille.nucleo.pagina import Pagina

from .ajustes import AjustesHojas, tamano_util
from .division import Division, Hoja


def resumir(ajustes: AjustesHojas, hoja: Pagina) -> Mensaje:
    """«6 hojas en 2 filas y 3 columnas, más guía e instrucciones. …». Lanza `ErrorHojas`."""
    pagina = ajustes.pagina(hoja)
    cuadricula = pagina.cuadricula
    if cuadricula.hojas == 1:
        return M_("Una sola hoja: el dibujo no se reparte.")
    filas = MN_("{n} fila", "{n} filas", cuadricula.filas)
    columnas = MN_("{n} columna", "{n} columnas", cuadricula.columnas)
    reparto = (
        M_("{hojas} hojas en {filas} y {columnas}, más guía e instrucciones.",
           hojas=cuadricula.hojas, filas=filas, columnas=columnas)
        if ajustes.opciones.guia else
        M_("{hojas} hojas en {filas} y {columnas}, más instrucciones.",
           hojas=cuadricula.hojas, filas=filas, columnas=columnas))
    if not (ajustes.ancho_mm and ajustes.alto_mm):
        return reparto
    ancho, alto = tamano_util(pagina)
    veces = min(ancho / ajustes.ancho_mm, alto / ajustes.alto_mm)
    return unir((reparto, M_(
        "El dibujo puede medir hasta {ancho:.0f} por {alto:.0f} mm, {veces} veces lo que ocupa en "
        "una hoja.", ancho=ajustes.ancho_mm * veces, alto=ajustes.alto_mm * veces,
        veces=f"{veces:.1f}".replace(".", ","))))


def hoja_de(division: Division, punto: Punto) -> Hoja:
    """La hoja de un punto. En la franja repetida, la que empieza en ella."""
    return division.hoja(
        bisect_right(division.cortes_filas, punto[0]),
        bisect_right(division.cortes_columnas, punto[1]))


def hoja_vecina(division: Division, punto: Punto, sentido: int) -> Hoja | None:
    """La hoja siguiente (1) o la anterior (-1) a la del punto, o None si no hay más."""
    indice = hoja_de(division, punto).numero - 1 + sentido
    return division.hojas[indice] if 0 <= indice < len(division.hojas) else None


def centro(hoja: Hoja) -> Punto:
    """El punto central de la hoja, que nunca está en la franja de la siguiente."""
    zona = hoja.zona
    return (zona.fila0 + zona.fila1) // 2, (zona.columna0 + zona.columna1) // 2


def anuncio(division: Division, hoja: Hoja) -> Mensaje:
    """«Hoja 2 de 6, fila 1, columna 2»."""
    return M_(
        "Hoja {hoja} de {total}, fila {fila}, columna {columna}", hoja=hoja.numero,
        total=len(division.hojas), fila=hoja.fila + 1, columna=hoja.columna + 1)
