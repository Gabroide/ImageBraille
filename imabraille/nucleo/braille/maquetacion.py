"""Reparto de texto braille en líneas y páginas."""

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace

from imabraille.i18n import M_
from imabraille.nucleo.braille.celdas import MATEMATICA, SALTO_LINEA
from imabraille.nucleo.braille.corte_formulas import corte_de_formula
from imabraille.nucleo.documento_braille import Bloque, Estilo, LineaBraille, PaginaTexto

# Puntos 3 y 6: es el guion en todas las tablas que se ofrecen.
GUION = 0x24
SANGRIA = 2
ANCHO_MINIMO = 5


# Línea braille o palabra, con su texto original.
_ConTexto = tuple[LineaBraille, str]


# Comienzo de la primera línea y de las siguientes en cada estilo.
_COMIENZOS: dict[Estilo, tuple[LineaBraille, LineaBraille]] = {
    Estilo.PARRAFO: ((0,) * SANGRIA, ()),
    Estilo.TITULO: ((), ()),
    Estilo.LISTA: ((GUION, 0), (0,) * SANGRIA),
}


class _Hojas:
    """Reparte en páginas las líneas que llegan; ninguna empieza con líneas en blanco."""

    def __init__(self, ancho: int, alto: int, reserva: Callable[[int], int]) -> None:
        self._ancho, self._alto, self._reserva = ancho, alto, reserva
        self._tras_blanco = True  # si lo último ha sido una línea en blanco, o no hay nada
        self.paginas: list[list[_ConTexto]] = [[]]

    @property
    def ancho(self) -> int:
        """Caracteres que caben en la próxima línea."""
        completas = len(self.paginas) - 1
        if len(self.paginas[-1]) == self._alto:
            return self._ancho - self._reserva(completas + 1)
        return self._ancho - (0 if self.paginas[-1] else self._reserva(completas))

    def anadir(self, linea: LineaBraille, texto: str) -> None:
        """Añade una línea; las que quedarían en blanco al principio de una página se saltan."""
        if len(self.paginas[-1]) == self._alto:
            self.paginas.append([])
        if linea or self.paginas[-1]:
            self.paginas[-1].append((tuple(m & ~MATEMATICA for m in linea), texto))
        self._tras_blanco = not linea

    def separar(self) -> None:
        """Añade una línea en blanco si la anterior no lo es."""
        if not self._tras_blanco:
            self.anadir((), "")


def maquetar(
    bloques: Iterable[Bloque], ancho: int, alto: int,
    reserva: Callable[[int], int] = lambda indice: 0,
) -> list[PaginaTexto]:
    """Páginas de `ancho` caracteres y `alto` líneas.

    Un bloque vacío deja una línea en blanco. `SALTO_LINEA` fuerza una línea nueva. Las celdas de
    una fórmula llevan `MATEMATICA` y no se reparten entre dos líneas si caben en una. `reserva` da
    las celdas que el texto deja libres al final de la primera línea de cada página, desde la 0.
    """
    if ancho < ANCHO_MINIMO or alto < 1:
        raise ValueError(
            M_("La página debe tener al menos {minimo} caracteres y una línea.",
               minimo=ANCHO_MINIMO))
    origen = tuple(list(bloques))  # siempre un objeto nuevo: identifica esta maquetación
    hojas = _Hojas(ancho, alto, reserva)
    for bloque in origen:
        vacio = not any(m not in (0, SALTO_LINEA) for m in bloque.mascaras)
        if vacio or bloque.estilo is Estilo.TITULO:
            hojas.separar()
        if not vacio:
            _colocar(bloque, hojas)
        if bloque.estilo is Estilo.TITULO:
            hojas.separar()
    return [
        replace(PaginaTexto.desde_lineas(*zip(*pagina)), bloques=origen)
        for pagina in hojas.paginas if pagina]


def _colocar(bloque: Bloque, hojas: _Hojas) -> None:
    primera, siguientes = _COMIENZOS[bloque.estilo]
    tramos = _partir(bloque.mascaras, SALTO_LINEA)
    textos = bloque.texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for numero, (tramo, texto) in enumerate(zip(tramos, textos + [""] * len(tramos))):
        palabras = _emparejar([palabra for palabra in _partir(tramo, 0) if palabra], texto)
        _repartir(palabras, hojas, siguientes if numero else primera, siguientes)


def _emparejar(palabras: list[LineaBraille], texto: str) -> list[_ConTexto]:
    """Da a cada palabra braille la suya del texto; si no hay las mismas, las reparte en orden."""
    # Los blancos fijos no separan: están dentro de una fórmula.
    escritas = [escrita for escrita in re.split(r"[ \t]+", texto) if escrita]
    total = len(palabras)
    return [
        (palabra, " ".join(escritas[n * len(escritas) // total:(n + 1) * len(escritas) // total]))
        for n, palabra in enumerate(palabras)]


def _repartir(
    palabras: list[_ConTexto], hojas: _Hojas, primera: LineaBraille, siguientes: LineaBraille
) -> None:
    """Corta por palabras; las que no caben en una línea entera se parten.

    Con guion, salvo dentro de una fórmula, donde sería un signo menos.
    """
    if not palabras:
        hojas.anadir((), "")
        return
    textos: list[str] = []
    actual, vacia = primera, True
    for palabra, texto in palabras:
        if not vacia and len(actual) + 1 + len(palabra) > hojas.ancho:
            hojas.anadir(actual, _unir(textos))
            actual, textos, vacia = siguientes, [], True
        if not vacia:
            actual += (0,)
        while len(actual) + len(palabra) > hojas.ancho:
            hueco = hojas.ancho - len(actual)
            corte, guion = corte_de_formula(palabra, hueco), ()
            if corte is None:
                corte, guion = hueco - 1, (GUION,)
            # El braille puede tener más signos que letras: el corte del texto es aproximado.
            letras = round(len(texto) * corte / len(palabra))
            trozo = texto[:letras] + ("-" if guion and letras else "")
            hojas.anadir(actual + palabra[:corte] + guion, _unir([*textos, trozo]))
            actual, palabra, textos, texto = siguientes, palabra[corte:], [], texto[letras:]
        actual += palabra
        textos.append(texto)
        vacia = False
    hojas.anadir(actual, _unir(textos))


def _unir(textos: list[str]) -> str:
    return " ".join(texto for texto in textos if texto)


def _partir(mascaras: Sequence[int], separador: int) -> list[LineaBraille]:
    partes: list[list[int]] = [[]]
    for mascara in mascaras:
        if mascara == separador:
            partes.append([])
        else:
            partes[-1].append(mascara)
    return [tuple(parte) for parte in partes]
