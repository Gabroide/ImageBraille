"""Generador de trabajos para las impresoras Index V5 (`modelos.py`).

Sigue `docs/PROTOCOLO_INDEX.md` (ESC D y modo gráfico de 4 puntos) y
`docs/FORMATOS_BRAILLE.md` (texto en modo transparente y salto de página).
"""

from collections.abc import Sequence

import numpy as np

from imabraille.i18n import M_, _
from imabraille.impresion.modelos import Encuadernacion, buscar_modelo
from imabraille.nucleo.braille.celdas import a_transparente
from imabraille.nucleo.caras import Reparto
from imabraille.nucleo.documento_braille import (
    LineaBraille,
    PaginaBraille,
    PaginaGrafica,
    comprobar_documento,
)
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import DISTANCIAS_MM, Pagina

ESC_D = b"\x1bD"
ENTRAR_GRAFICO = b"\x1b\x07"
SALIR_GRAFICO = b"\x1b\x06"
TEXTO_TRANSPARENTE = b"\x1b\\"
SALTO_PAGINA = b"\x0c"
FIN_DOCUMENTO = b"\x1a"
FIN_FILA = b"\r\n"
BYTE_VACIO = 0x40
LARGO_MAX_TRANSPARENTE = 127

IMPACTOS_MIN, IMPACTOS_MAX = 1, 3

# Peso de cada una de las 4 filas de puntos de una celda.
_PESOS_FILA = np.array([1, 2, 4, 8], dtype=np.uint8)


def codigo_distancia(distancia_mm: float) -> int:
    """Número n del parámetro GDn para una distancia entre puntos."""
    centesimas = [round(d * 100) for d in DISTANCIAS_MM]
    return centesimas.index(round(distancia_mm * 100))


def codigo_dp(pagina: Pagina, encuadernacion: Encuadernacion, doble_cara: bool) -> int:
    """DP del modelo de la página. Lanza `ValueError` si no la admite o la hoja no cabe."""
    modelo = buscar_modelo(pagina.modelo)
    if encuadernacion is Encuadernacion.CUADERNILLO:
        problema = modelo.problema_cuadernillo(pagina.ancho_mm, pagina.alto_mm)
        if problema is not None:
            raise ValueError(problema)
    return modelo.codigo_dp(encuadernacion, doble_cara)


def cabecera(
    pagina: Pagina, copias: int, impactos: int, doble_cara: bool = False,
    encuadernacion: Encuadernacion = Encuadernacion.NORMAL,
) -> bytes:
    """ESC D con los parámetros del documento, terminado en «;»."""
    partes = ["TM0", "BI0", "FO0"]
    if copias != 1:
        partes.append(f"MC{copias}")
    partes += [
        f"MI{impactos}",
        f"DP{codigo_dp(pagina, encuadernacion, doble_cara)}",
        "TD0",
        f"GD{codigo_distancia(pagina.distancia_mm)}",
        "PN0",
        f"CH{pagina.caracteres_por_linea}",
        f"LP{pagina.lineas_por_pagina}",
        "LS50",
        "BT0",
    ]
    return ESC_D + ",".join(partes).encode("ascii") + b";"


def codificar_matriz(puntos: np.ndarray) -> bytes:
    """Filas de celdas: un byte por columna de puntos, sin «@» finales."""
    filas, columnas = puntos.shape
    if filas % 4 or columnas % 2:
        raise ValueError(_("La malla debe tener filas múltiplo de 4 y columnas de 2."))
    celdas = puntos.reshape(filas // 4, 4, columnas).astype(np.uint8)
    codigos = np.einsum("aic,i->ac", celdas, _PESOS_FILA) + BYTE_VACIO
    salida = bytearray()
    for fila in codigos.astype(np.uint8):
        salida += fila.tobytes().rstrip(b"@") + FIN_FILA
    return bytes(salida)


def codificar_linea_texto(linea: LineaBraille) -> bytes:
    """Línea de texto en modo transparente, terminada en CR LF."""
    if len(linea) > LARGO_MAX_TRANSPARENTE:
        raise ValueError(
            _("La línea tiene {n} celdas; la impresora admite {maximo}.").format(
                n=len(linea), maximo=LARGO_MAX_TRANSPARENTE)
        )
    if not any(linea):
        return FIN_FILA
    return TEXTO_TRANSPARENTE + bytes([len(linea), 0]) + a_transparente(linea) + FIN_FILA


def generar_trabajo(
    malla: MallaPuntos, pagina: Pagina, copias: int = 1, impactos: int = 1
) -> bytes:
    """Bytes completos de un trabajo gráfico para la impresora."""
    return generar_documento([PaginaGrafica(malla)], pagina, copias, impactos)


def generar_documento(
    paginas: Sequence[PaginaBraille], pagina: Pagina, copias: int = 1, impactos: int = 1,
    doble_cara: bool = False, encuadernacion: Encuadernacion = Encuadernacion.NORMAL,
) -> bytes:
    """Bytes completos de un trabajo con páginas de texto y gráficas.

    A doble cara, `paginas` son las caras seguidas, con las vacías (`Reparto.caras`).
    El plegado en Z y el cuadernillo son solo para trabajos sin gráficas.
    """
    comprobar_documento(paginas, pagina)
    if encuadernacion is not Encuadernacion.NORMAL and any(
            isinstance(hoja, PaginaGrafica) for hoja in paginas):
        raise ValueError(M_("Las páginas gráficas se imprimen en hojas sueltas, a una cara."))
    if copias < 1:
        raise ValueError(_("El número de copias debe ser al menos 1."))
    if not IMPACTOS_MIN <= impactos <= IMPACTOS_MAX:
        raise ValueError(
            _("Los impactos por punto deben estar entre {minimo} y {maximo}.").format(
                minimo=IMPACTOS_MIN, maximo=IMPACTOS_MAX)
        )
    cuerpo = SALTO_PAGINA.join(_codificar_pagina(hoja) for hoja in paginas)
    return (
        cabecera(pagina, copias, impactos, doble_cara, encuadernacion) + cuerpo + FIN_DOCUMENTO)


def generar_trabajos(
    reparto: Reparto, pagina: Pagina, copias: int = 1, impactos: int = 1,
    encuadernacion: Encuadernacion = Encuadernacion.NORMAL,
) -> list[bytes]:
    """Un trabajo por cada tramo seguido de texto o de gráficos, en orden de envío.

    Con varios tramos, las copias repiten la serie entera para que salgan ordenadas.
    La encuadernación solo se aplica a los tramos de texto.
    """
    partes = reparto.trabajos() or [reparto]
    if copias < 1:
        raise ValueError(_("El número de copias debe ser al menos 1."))
    veces = 1 if len(partes) > 1 else copias
    return [
        generar_documento(
            parte.caras, pagina, veces, impactos, parte.doble_cara,
            Encuadernacion.NORMAL if _es_grafico(parte) else encuadernacion)
        for parte in partes
    ] * (copias if len(partes) > 1 else 1)


def _es_grafico(parte: Reparto) -> bool:
    return any(isinstance(hoja, PaginaGrafica) for hoja in parte.paginas)


def _codificar_pagina(hoja: PaginaBraille) -> bytes:
    if isinstance(hoja, PaginaGrafica):
        return ENTRAR_GRAFICO + codificar_matriz(hoja.malla.matriz) + SALIR_GRAFICO
    return b"".join(codificar_linea_texto(linea) for linea in hoja.lineas)
