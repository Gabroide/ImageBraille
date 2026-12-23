"""Prueba física de las fórmulas: 20 en código matemático y, aparte, su LaTeX para compararlas."""

from imabraille.nucleo.braille.maquetacion import Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import a_bloque, marcar
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.pagina import Pagina

FORMULAS = (
    r"3,5",
    r"\frac{1}{2}",
    r"x^2",
    r"\sqrt{2}",
    r"\sqrt[3]{8}",
    r"|x|",
    r"2\pi",
    r"25\%",
    r"a_1+a_2",
    r"(2;5)",
    r"[2;5]",
    r"2x+1\leq 5",
    r"\frac{x+1}{x-2}",
    r"A=\pi r^2",
    r"x^2-5x+6=0",
    r"\sqrt{x^2+1}",
    r"\left|\frac{x}{3}\right|>1",
    r"\begin{cases}x+y=5\\x-y=1\end{cases}",
    r"f(x)=\begin{cases}x^2 & x<0\\2x+1 & x\geq 0\end{cases}",
    r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}",
)


def prueba_cmu(pagina: Pagina) -> list[PaginaBraille]:
    """Las fórmulas numeradas y, desde otra página, su LaTeX con los mismos números.

    Lanza `ErrorTraduccion`.
    """
    def paginas(titulo: str, textos: list[str]) -> list[PaginaBraille]:
        bloques = [a_bloque(titulo, Tabla.ESPANOL, Estilo.TITULO)]
        bloques += [
            a_bloque(f"{numero}. {texto}", Tabla.ESPANOL) for numero, texto in enumerate(textos, 1)]
        return [*maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)]

    return [
        *paginas("Fórmulas en CMU", [marcar(f"${latex}$") for latex in FORMULAS]),
        *paginas("Las mismas en LaTeX", list(FORMULAS))]
