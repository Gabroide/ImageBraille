"""Texto con fórmulas: separa los tramos, traduce cada uno con su motor y los une.

Dentro del programa, una fórmula viaja incrustada en su frase entre tres caracteres de uso privado,
para poder guardarla, volver a traducirla con otra tabla y sacar de ella el texto en tinta.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from imabraille.i18n import M_
from imabraille.nucleo.braille.celdas import MATEMATICA
from imabraille.nucleo.braille.matematicas import ErrorMatematicas, MotorCMU
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import ErrorTraduccion, Traductor
from imabraille.nucleo.documento_braille import Bloque, Estilo

_INICIO, _ENTRE, _FIN = "\ue000", "\ue001", "\ue002"
_INCRUSTADA = re.compile(f"{_INICIO}([^{_FIN}]*){_FIN}")
_DOLARES = re.compile(r"\\\$|\$((?:\\.|[^$\\\n])*)\$|\$")
_MATHML = "<math"
_BLANCO_FIJO = "\u00a0"


class ErrorFormula(ErrorTraduccion):
    """Una fórmula escrita por el usuario no se puede traducir."""


@dataclass(frozen=True)
class Formula:
    """Fórmula en LaTeX o en MathML (`<math>…`), y cómo se escribe en tinta.

    `palabras` es lo que se traduce si no se puede escribir en CMU; sin ellas, es un error.
    """

    codigo: str
    tinta: str
    palabras: str = ""


Tramo = str | Formula


def separar(texto: str) -> list[Tramo]:
    """Tramos de texto y fórmulas LaTeX entre signos «$». «\\$» es un dólar literal.

    Lanza `ErrorFormula` si un «$» no tiene pareja en su línea.
    """
    tramos: list[Tramo] = [""]
    final = 0
    for hallado in _DOLARES.finditer(texto):
        tramos[-1] += texto[final:hallado.start()]
        final = hallado.end()
        if hallado[1] is not None:
            tramos += [Formula(hallado[1], hallado[0]), ""]
        elif hallado[0] == "$":
            raise ErrorFormula(M_(
                "Hay un signo «$» sin pareja en «{texto}». Las fórmulas van entre dos signos «$»; "
                "para escribir un dólar, ponga «\\$».", texto=_linea_de(texto, hallado.start())))
        else:
            tramos[-1] += "$"
    tramos[-1] += texto[final:]
    return [tramo for tramo in tramos if tramo]


def _linea_de(texto: str, posicion: int) -> str:
    return texto[texto.rfind("\n", 0, posicion) + 1:].split("\n")[0].strip()


def incrustar(formula: Formula) -> str:
    """La fórmula como un trozo de texto que `a_bloque` reconoce."""
    return _INICIO + _ENTRE.join((formula.codigo, formula.tinta, formula.palabras)) + _FIN


def marcar(texto: str) -> str:
    """El texto del usuario con sus fórmulas incrustadas. Lanza como `separar`."""
    return "".join(t if isinstance(t, str) else incrustar(t) for t in separar(texto))


def marcar_linea(linea: str) -> str:
    """Como `marcar`, pero una línea sin ningún «$» es toda ella una fórmula."""
    if "$" in linea:
        return marcar(linea)
    latex = linea.strip()
    return incrustar(Formula(latex, f"${latex}$"))


def lleva_formulas(texto: str) -> bool:
    """Si tiene alguna fórmula incrustada."""
    return _INCRUSTADA.search(texto) is not None


def en_tinta(texto: str) -> str:
    """El texto con sus fórmulas incrustadas como se leen en pantalla y en papel."""
    return "".join(t if isinstance(t, str) else t.tinta for t in _tramos(texto))


def a_bloque(
    texto: str, tabla: Tabla, estilo: Estilo = Estilo.PARRAFO, avisos: list[str] | None = None
) -> Bloque:
    """Bloque de un texto que puede llevar fórmulas incrustadas.

    Las que tienen palabras se escriben con ellas si no se pueden pasar a CMU; el motivo se añade
    a `avisos`. En las demás lanza `ErrorFormula`, y `ErrorTraduccion` si falla el texto.
    """
    traductor = Traductor()
    tramos = _tramos(texto)
    mascaras: list[int] = []
    tinta = ""
    for numero, tramo in enumerate(tramos):
        if isinstance(tramo, str):
            mascaras += traductor.a_braille(tramo, tabla)
            tinta += tramo
            continue
        try:
            celdas = _celdas(tramo)
        except ErrorMatematicas as error:
            if not tramo.palabras:
                raise ErrorFormula(M_(
                    "Fórmula «{formula}»: {error}", formula=tramo.tinta, error=error)) from error
            if avisos is not None:
                aviso = M_(
                    "La fórmula «{formula}» va con palabras y no en código matemático. {motivo}",
                    formula=tramo.tinta, motivo=error)
                avisos += [aviso] if aviso not in avisos else []
            mascaras += traductor.a_braille(tramo.palabras, tabla)
            tinta += tramo.palabras
            continue
        if _separada(tramos[numero + 1:]):
            while celdas and celdas[-1] == MATEMATICA:
                celdas.pop()
        mascaras += celdas
        # En braille la fórmula cuenta como una palabra: en tinta, también.
        tinta += _BLANCO_FIJO.join(tramo.tinta.split())
    return Bloque(mascaras, estilo, tinta, texto if len(tramos) > 1 or tinta != texto else "")


def _celdas(formula: Formula) -> list[int]:
    motor = MotorCMU()
    traducir = (
        motor.mathml_a_braille if formula.codigo.startswith(_MATHML) else motor.latex_a_braille)
    return [mascara | MATEMATICA for mascara in traducir(formula.codigo)]


def _separada(siguientes: Sequence[Tramo]) -> bool:
    """Si detrás ya hay un blanco o nada.

    El blanco con el que acaban algunas fórmulas solo se conserva ante otro signo: sin él,
    «1/2,» se leería como 1/21.
    """
    if not siguientes:
        return True
    return isinstance(siguientes[0], str) and siguientes[0][0].isspace()


def _tramos(texto: str) -> list[Tramo]:
    partes = _INCRUSTADA.split(texto)  # los impares son fórmulas
    return [
        Formula(*parte.split(_ENTRE)) if numero % 2 else parte
        for numero, parte in enumerate(partes) if parte]
