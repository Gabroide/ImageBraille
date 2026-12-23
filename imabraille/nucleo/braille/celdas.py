"""Conversión entre máscaras de 6 puntos y los formatos braille.

La máscara lleva el punto 1 en el bit 0 y el punto 6 en el bit 5. En las listas
de máscaras, `SALTO_LINEA` separa las líneas; en los textos equivale a «\\n».
"""

from collections.abc import Iterable, Sequence
from enum import Enum

from imabraille.i18n import M_

SALTO_LINEA = -1
# Se suma a cada celda de una fórmula, también a sus blancos, hasta que se maqueta: así no se
# parte como una palabra.
MATEMATICA = 64

_BASE_UNICODE = 0x2800
_UNICODE = "".join(chr(_BASE_UNICODE + mascara) for mascara in range(64))
_NABA = ' A1B\'K2L@CIF/MSP"E3H9O6R^DJG>NTQ,*5<-U8V.%[$+X!&;:4\\0Z7(_?W]#Y)='
# En BRF, estos caracteres equivalen a los 32 anteriores de la tabla ASCII.
_MINUSCULAS_BRF = {codigo: codigo - 32 for codigo in range(ord("`"), ord("~") + 1)}


class VarianteBra(Enum):
    """Tablas de caracteres del formato BRA (las `es-*.dis` de liblouis)."""

    ES_NUEVA = ' a,b.k;l\'cifímsp@e:h}o+r^djgÌntq_1?2-u<v{396óxé&"5*8>z=á%4w7#yú\\'
    ES_ANTIGUA = ' a,b.k;l\'cif/msp@e:h}o+r^djg|ntq_1?2-u<v{3960x$&"5*8>z=(%4w7#y)\\'


VARIANTE_BRA = VarianteBra.ES_ANTIGUA
CODIFICACION_BRA = "cp1252"


class CeldaNoValida(ValueError):
    """Un carácter, byte o máscara no corresponde a ninguna celda de 6 puntos."""


def a_unicode(mascaras: Iterable[int]) -> str:
    """Texto en braille Unicode."""
    return _a_texto(mascaras, _UNICODE)


def desde_unicode(texto: str) -> list[int]:
    """Máscaras de un texto en braille Unicode de 6 puntos."""
    return _desde_texto(texto, _UNICODE)


def a_brf(mascaras: Iterable[int]) -> str:
    """Texto en North American Braille ASCII."""
    return _a_texto(mascaras, _NABA)


def desde_brf(texto: str) -> list[int]:
    """Máscaras de un texto BRF; acepta mayúsculas y minúsculas."""
    return _desde_texto(texto.translate(_MINUSCULAS_BRF), _NABA)


def a_bra(mascaras: Iterable[int], variante: VarianteBra = VARIANTE_BRA) -> str:
    """Texto BRA con la variante indicada."""
    return _a_texto(mascaras, variante.value)


def desde_bra(texto: str, variante: VarianteBra = VARIANTE_BRA) -> list[int]:
    """Máscaras de un texto BRA con la variante indicada."""
    return _desde_texto(texto, variante.value)


def a_transparente(mascaras: Iterable[int]) -> bytes:
    """Bytes del modo transparente de Index de una sola línea."""
    return bytes((m & 7) | (m >> 3) << 4 for m in map(_comprobar, mascaras))


def desde_transparente(datos: bytes) -> list[int]:
    """Máscaras de una línea en modo transparente."""
    for byte in datos:
        if byte & 0x88:
            raise CeldaNoValida(M_("El byte {byte:02X} no es una celda de 6 puntos.", byte=byte))
    return [(byte & 7) | (byte >> 4) << 3 for byte in datos]


def _comprobar(mascara: int) -> int:
    if not 0 <= mascara < 64:
        raise CeldaNoValida(M_(
            "La máscara {mascara} no es una celda de 6 puntos.", mascara=mascara))
    return mascara


def _a_texto(mascaras: Iterable[int], caracteres: Sequence[str]) -> str:
    return "".join(
        "\n" if m == SALTO_LINEA else caracteres[_comprobar(m)] for m in mascaras
    )


def _desde_texto(texto: str, caracteres: Sequence[str]) -> list[int]:
    indice = {caracter: mascara for mascara, caracter in enumerate(caracteres)}
    indice["\n"] = SALTO_LINEA
    try:
        return [indice[caracter] for caracter in texto.replace("\r\n", "\n")]
    except KeyError as error:
        raise CeldaNoValida(M_(
            "El carácter {caracter} no existe en este formato braille.",
            caracter=repr(error.args[0]))) from None
