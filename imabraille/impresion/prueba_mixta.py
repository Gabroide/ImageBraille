"""Prueba física de un trabajo con texto, gráfico y texto."""

from imabraille.impresion.calibracion import pagina_marco
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.pagina import Pagina

_TITULO = "Prueba de texto"
_PRIMERA = "a b c d e f g h i j k l m n ñ o p q r s t u v w x y z"
_ULTIMA = "Esta es la última página. Antes hay una página gráfica."


def prueba_texto_mixto(pagina: Pagina) -> list[PaginaBraille]:
    """Una página de texto, una gráfica (marco y F) y otra de texto."""
    traductor = Traductor()

    def texto(parrafo: str) -> list[PaginaBraille]:
        bloques = [
            Bloque(traductor.a_braille(_TITULO, Tabla.ESPANOL), Estilo.TITULO),
            Bloque(traductor.a_braille(parrafo, Tabla.ESPANOL)),
        ]
        return [*maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)]

    return [*texto(_PRIMERA), PaginaGrafica(pagina_marco(pagina)), *texto(_ULTIMA)]
