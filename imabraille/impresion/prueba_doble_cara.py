"""Prueba física de doble cara y numeración: tres caras de texto, una gráfica y dos de texto."""

from imabraille.impresion.calibracion import pagina_marco
from imabraille.nucleo.braille.maquetacion import maquetar
from imabraille.nucleo.braille.numeracion import numerar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.caras import Reparto, repartir
from imabraille.nucleo.documento_braille import Bloque, Estilo, PaginaBraille, PaginaGrafica
from imabraille.nucleo.pagina import Pagina


def prueba_doble_cara(pagina: Pagina) -> Reparto:
    """Páginas llenas de renglones que dicen su número y el de su página, ya numeradas."""
    traductor = Traductor()
    ancho, alto = pagina.caracteres_por_linea, pagina.lineas_por_pagina

    def texto(numero: int) -> list[PaginaBraille]:
        frases = [(f"Página {numero}", Estilo.TITULO)]
        # El título y la línea en blanco que lo sigue ocupan dos líneas.
        frases += [(f"Línea {n} de la página {numero}", Estilo.LISTA) for n in range(3, alto + 1)]
        return [*maquetar(
            [Bloque(traductor.a_braille(frase, Tabla.ESPANOL), estilo) for frase, estilo in frases],
            ancho, alto)]

    paginas = [
        *texto(1), *texto(2), *texto(3), PaginaGrafica(pagina_marco(pagina)), *texto(5), *texto(6)]
    return repartir([numerar(paginas, ancho, alto)], doble_cara=True)
