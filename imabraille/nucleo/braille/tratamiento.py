"""Tratamiento de textos: representaciones del braille, páginas en líneas seguidas y avisos."""

import codecs
import re
from collections.abc import Callable, Iterable, Sequence
from difflib import SequenceMatcher
from enum import Enum

from imabraille.i18n import MN_, M_, N_, unir
from imabraille.nucleo.braille.celdas import (
    SALTO_LINEA,
    CeldaNoValida,
    a_bra,
    a_brf,
    a_unicode,
    desde_bra,
    desde_brf,
    desde_unicode,
)
from imabraille.nucleo.braille.maquetacion import maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import (
    ErrorFormula, a_bloque, marcar, marcar_linea,
)
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.documento_braille import Estilo, LineaBraille, PaginaTexto

MAX_AVISOS = 10
# Líneas de sobra para maquetar una fórmula sin repartirla en páginas.
_SIN_LIMITE = 10_000
# liblouis escribe las celdas que no sabe traducir como «\456/», con sus puntos.
_SIN_TRADUCIR = re.compile(r"\\([1-6]+)/")


class Representacion(Enum):
    """Forma de escribir el braille en pantalla: nombre visible y conversiones."""

    UNICODE = (N_("Unicode"), a_unicode, lambda texto: desde_unicode(texto.replace(" ", "\u2800")))
    BRF = (N_("ASCII de BRF"), a_brf, desde_brf)
    BRA = (N_("ASCII de BRA"), a_bra, desde_bra)

    def __init__(
        self,
        nombre: str,
        escribir: Callable[[Iterable[int]], str],
        interpretar: Callable[[str], list[int]],
    ) -> None:
        self.nombre = nombre
        self._escribir = escribir
        self._interpretar = interpretar

    def mostrar(self, lineas: Iterable[LineaBraille]) -> str:
        """Texto con una línea por cada línea braille."""
        return "\n".join(self._escribir(linea) for linea in lineas)

    def leer(self, texto: str) -> list[LineaBraille]:
        """Líneas de máscaras. Lanza `CeldaNoValida` con el número de línea."""
        lineas = []
        for numero, linea in enumerate(texto.split("\n"), 1):
            try:
                lineas.append(tuple(self._interpretar(linea)))
            except CeldaNoValida as error:
                raise CeldaNoValida(M_(
                    "Línea {numero}: {error}", numero=numero, error=error)) from None
        return lineas


def texto_a_paginas(texto: str, tabla: Tabla, ancho: int, alto: int) -> list[PaginaTexto]:
    """Traduce y maqueta un texto; cada línea es un párrafo, con sus fórmulas entre signos «$».

    Lanza `ErrorTraduccion`; si falla una fórmula, con el número de línea.
    """
    bloques = []
    for numero, linea in enumerate(texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        try:
            bloques.append(a_bloque(marcar(linea), tabla))
        except ErrorFormula as error:
            raise ErrorFormula(M_(
                "Línea {numero}: {error}", numero=numero, error=error)) from error
    return maquetar(bloques, ancho, alto)


def linea_matematica(linea: str, tabla: Tabla, ancho: int) -> list[LineaBraille]:
    """Líneas braille de una fórmula LaTeX, o de un texto con fórmulas entre signos «$».

    Lanza `ErrorTraduccion`.
    """
    hoja, = maquetar([a_bloque(marcar_linea(linea), tabla, Estilo.TITULO)], ancho, _SIN_LIMITE)
    return list(hoja.lineas)


def lineas_a_texto(lineas: Sequence[LineaBraille], tabla: Tabla) -> str:
    """Texto en tinta con las mismas líneas que el braille."""
    mascaras: list[int] = []
    for numero, linea in enumerate(lineas):
        if numero:
            mascaras.append(SALTO_LINEA)
        mascaras += linea
    return Traductor().a_texto(mascaras, tabla)


def paginas_a_lineas(paginas: Sequence[PaginaTexto], alto: int) -> list[LineaBraille]:
    """Une las páginas; se completan con líneas vacías para que cada una empiece en su sitio."""
    lineas: list[LineaBraille] = []
    for pagina in paginas:
        if lineas:
            lineas += [()] * (-len(lineas) % alto)
        lineas += pagina.lineas or ((),)
    return lineas


def paginas_a_tinta(paginas: Sequence[PaginaTexto], alto: int) -> list[str]:
    """Texto original de cada línea que da `paginas_a_lineas`; vacío si no se conoce."""
    textos: list[str] = []
    for pagina in paginas:
        textos += [""] * (-len(textos) % alto)
        textos += pagina.tinta or [""] * max(len(pagina.lineas), 1)
    return textos


def emparejar_tinta(
    lineas: Sequence[LineaBraille], originales: Sequence[LineaBraille], tinta: Sequence[str]
) -> list[str]:
    """Texto de cada línea que sigue igual que en `originales`; vacío en las cambiadas a mano."""
    textos = [""] * len(lineas)
    comparador = SequenceMatcher(None, originales, lineas, autojunk=False)
    for antes, ahora, cuantas in comparador.get_matching_blocks():
        textos[ahora:ahora + cuantas] = tinta[antes:antes + cuantas]
    return textos


def lineas_a_paginas(
    lineas: Sequence[LineaBraille], alto: int, tinta: Sequence[str] = ()
) -> list[PaginaTexto]:
    """Reparte en páginas de `alto` líneas, sin páginas vacías al final."""
    paginas = [
        PaginaTexto.desde_lineas(lineas[inicio:inicio + alto], tinta[inicio:inicio + alto])
        for inicio in range(0, len(lineas), alto)
    ]
    while paginas and not paginas[-1].lineas:
        paginas.pop()
    return paginas


def signos_sin_traducir(texto: str) -> list[tuple[int, str]]:
    """Línea (desde 1) y puntos de cada celda que quedó sin traducir al pasar a tinta."""
    return [
        (numero, signo.group(1))
        for numero, linea in enumerate(texto.split("\n"), 1)
        for signo in _SIN_TRADUCIR.finditer(linea)
    ]


def mensaje_avisos(signos: Sequence[tuple[int, str]]) -> str:
    """Un renglón por línea con signos sin traducir; vacío si no hay ninguno."""
    if not signos:
        return ""
    por_linea: dict[int, list[str]] = {}
    for linea, puntos in signos:
        por_linea.setdefault(linea, []).append("-".join(puntos))
    renglones = [M_("Signos sin traducir: {n}.", n=len(signos))]
    renglones += [
        M_("Línea {linea}: puntos {puntos}.", linea=linea, puntos=", ".join(puntos))
        for linea, puntos in list(por_linea.items())[:MAX_AVISOS]
    ]
    if len(por_linea) > MAX_AVISOS:
        renglones.append(
            MN_("Y en {n} línea más.", "Y en {n} líneas más.", len(por_linea) - MAX_AVISOS))
    return unir(renglones, "\n")


def contar(texto: str) -> tuple[int, int]:
    """Líneas y caracteres, sin contar los saltos de línea."""
    saltos = texto.count("\n")
    return (saltos + 1 if texto else 0), len(texto) - saltos


def decodificar_texto(datos: bytes) -> str:
    """Texto de un `.txt`: UTF-8, UTF-16 con marca inicial o, si no, la página de Windows."""
    if datos.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        texto = datos.decode("utf-16", "replace")
    else:
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", "replace")
    return texto.replace("\r\n", "\n").replace("\r", "\n")
