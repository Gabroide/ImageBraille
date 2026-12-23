"""Por dónde se parte una fórmula que no cabe en una línea."""

import re
from collections.abc import Sequence

from imabraille.nucleo.braille.celdas import MATEMATICA

_TEXTO = "·"  # celda que no es de una fórmula
_RELLENO = "⠿"  # en lugar de una fracción, que no se parte
# «1/6» se escribe con el denominador en la parte baja de la celda y un blanco detrás: ni ese signo
# es un operador ni ese blanco separa nada.
_FRACCION = re.compile("⠼[⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚]+[⠂⠆⠒⠲⠢⠖⠶⠦⠔⠴]+(?=[⠀·]|$)⠀?")
# Más, menos, igual, menor o igual y mayor o igual. Tras un signo que abre o que pide otro número,
# el menos es parte de ese número.
_OPERADOR = re.compile("(?:[⠪⠕]⠶|(?<=[^·⠀⠡⠌⠢⠣⠷⠱⠖⠤⠶⠪⠕⠦⠒])[⠖⠤⠶])(?![⠖⠤⠶⠒⠄⠀·]|$)")
# La barra del valor absoluto lleva su propio blanco.
_BLANCO = re.compile("(?<=[^·⠸])⠀(?!$)")


def corte_de_formula(palabra: Sequence[int], hueco: int) -> int | None:
    """Celdas de `palabra` que van en la línea, si se parte dentro de una fórmula.

    Se busca el último blanco que caiga en el `hueco`; si no hay, el último operador, que se queda
    al final de la línea; y si tampoco, se llena la línea. Es None si ahí no hay una fórmula.
    """
    escrita = "".join(
        chr(0x2800 + (celda ^ MATEMATICA)) if celda & MATEMATICA else _TEXTO for celda in palabra)
    sin_fracciones = _FRACCION.sub(lambda hallada: _RELLENO * len(hallada[0]), escrita)
    for patron in (_BLANCO, _OPERADOR):
        cortes = [h.end() for h in patron.finditer(sin_fracciones) if h.end() <= hueco]
        if cortes:
            return cortes[-1]
    return hueco if escrita[hueco - 1] != _TEXTO else None
