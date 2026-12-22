"""Escritura de documentos braille en cada formato y lectura de BRF y BRA."""

from collections.abc import Callable, Sequence
from enum import Enum
from pathlib import Path

from imabraille.i18n import N_, _
from imabraille.impresion.index_v5 import generar_documento
from imabraille.impresion.tinta_pdf import OpcionesTinta, generar_tinta
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.braille.celdas import (
    CODIFICACION_BRA,
    VARIANTE_BRA,
    CeldaNoValida,
    VarianteBra,
    a_bra,
    a_brf,
    a_unicode,
    desde_bra,
    desde_brf,
)
from imabraille.nucleo.braille.imagen_texto import malla_a_texto
from imabraille.nucleo.documento_braille import (
    LineaBraille,
    PaginaBraille,
    PaginaGrafica,
    PaginaTexto,
    comprobar_documento,
)
from imabraille.nucleo.pagina import Pagina

_FIN_LINEA = "\r\n"
_SALTO_PAGINA = "\f"
_FIN_ARCHIVO = "\x1a"


class Formato(Enum):
    """Formatos de exportación, con su nombre visible y su extensión."""

    IBE = (N_("Trabajo para impresora Index"), ".ibe")
    BRF = (N_("Braille ASCII"), ".brf")
    BRA = (N_("Braille español"), ".bra")
    TXT = (N_("Texto en braille Unicode"), ".txt")
    PDF = (N_("PDF en tinta"), ".pdf")
    MICROCAPSULADO = (N_("PDF para papel microcapsulado"), ".pdf")

    def __init__(self, nombre: str, extension: str) -> None:
        self.nombre = nombre
        self.extension = extension


FORMATOS_IMAGEN = (Formato.IBE, Formato.BRF, Formato.BRA)
FORMATOS_TEXTO = (*FORMATOS_IMAGEN, Formato.TXT)
FORMATOS_LOTE = (*FORMATOS_IMAGEN, Formato.PDF, Formato.MICROCAPSULADO)


def completar_ruta(
    ruta: Path, formatos: Sequence[Formato], elegido: Formato
) -> tuple[Path, Formato]:
    """Manda la extensión escrita; si no es de ningún formato, se añade la del elegido."""
    for formato in formatos:
        if ruta.suffix.lower() == formato.extension:
            return ruta, formato
    return ruta.with_name(ruta.name + elegido.extension), elegido


def exportar(
    paginas: Sequence[PaginaBraille], pagina: Pagina, formato: Formato, impactos: int = 1,
    tinta: AjustesTinta = AjustesTinta(), doble_cara: bool = False,
) -> bytes:
    """Contenido del archivo. `impactos` y `doble_cara` solo cuentan en el trabajo para Index; `tinta`, en el PDF.

    El PDF para papel microcapsulado tiene otras opciones y lo hace `generar_microcapsulado`.
    """
    if formato is Formato.IBE:
        return generar_documento(paginas, pagina, impactos=impactos, doble_cara=doble_cara)
    if formato is Formato.PDF:
        return generar_tinta(paginas, OpcionesTinta(pagina, tinta))
    comprobar_documento(paginas, pagina)
    if formato is Formato.BRF:
        return _escribir(paginas, a_brf).encode("ascii")
    if formato is Formato.BRA:
        return _escribir(paginas, a_bra).encode(CODIFICACION_BRA)
    return _escribir(paginas, a_unicode).encode("utf-8")


def leer_brf(datos: bytes) -> list[PaginaTexto]:
    """Páginas de un archivo BRF."""
    return _leer(datos, "ascii", desde_brf)


def leer_bra(
    datos: bytes, variante: VarianteBra = VARIANTE_BRA, codificacion: str = CODIFICACION_BRA
) -> list[PaginaTexto]:
    """Páginas de un archivo BRA."""
    return _leer(datos, codificacion, lambda texto: desde_bra(texto, variante))


def _escribir(
    paginas: Sequence[PaginaBraille], convertir: Callable[[LineaBraille], str]
) -> str:
    textos = []
    for hoja in paginas:
        texto = malla_a_texto(hoja.malla) if isinstance(hoja, PaginaGrafica) else hoja
        textos.append("".join(convertir(linea) + _FIN_LINEA for linea in texto.lineas))
    return _SALTO_PAGINA.join(textos)


def _leer(
    datos: bytes, codificacion: str, convertir: Callable[[str], list[int]]
) -> list[PaginaTexto]:
    try:
        texto = datos.decode(codificacion)
    except UnicodeDecodeError as error:
        raise CeldaNoValida(
            _("El byte {byte:02X} no existe en este formato braille. "
              "Compruebe que el archivo es del formato elegido.").format(byte=datos[error.start])
        ) from None
    texto = texto.rstrip(_FIN_ARCHIVO).replace(_FIN_LINEA, "\n").replace("\r", "\n")
    # Un salto de página al final cierra la última página; no abre otra.
    partes = texto.removesuffix(_SALTO_PAGINA).split(_SALTO_PAGINA)
    return [PaginaTexto.desde_lineas(map(convertir, parte.split("\n"))) for parte in partes]
