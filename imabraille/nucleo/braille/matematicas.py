"""Fórmulas en el Código Matemático Unificado (CMU) con MathCAT."""

import importlib.util
import re
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from types import ModuleType

from latex2mathml.converter import convert
from sympy import Expr, Function, Mul, Piecewise, log
from sympy.printing.mathml import MathMLPresentationPrinter

from imabraille.i18n import M_
from imabraille.nucleo.braille.celdas import CeldaNoValida, desde_unicode
from imabraille.nucleo.funciones.descripcion import sacar_logaritmo, separar_producto

CARPETA = Path(__file__).resolve().parents[3] / "vendor" / "mathcat"
MODULO = "libmathcat_py"

_PREFERENCIAS = {
    "Language": "es",
    "DecimalSeparator": ",",
    "BrailleCode": "CMU",
    # Sin esto, MathCAT marca el elemento explorado con los puntos 7 y 8.
    "BrailleNavHighlight": "Off",
}
# latex2mathml no rechaza las órdenes que no conoce: las deja escritas con su barra.
_ORDEN_DESCONOCIDA = re.compile(r">(\\[A-Za-z]+)<")
_SENO = ("<mi>sin</mi>", "<mi>sen</mi>")


class ErrorMatematicas(Exception):
    """No se puede escribir la fórmula en CMU; el mensaje dice cómo resolverlo."""


class _MathCAT:
    """Llamadas a la biblioteca, que guarda su estado en cada hilo: todas van en uno propio."""

    def __init__(self, carpeta: Path) -> None:
        ruta = carpeta / f"{MODULO}.pyd"
        if not ruta.is_file() or not (carpeta / "Rules").is_dir():
            raise ErrorMatematicas(M_(
                "Falta la biblioteca de braille matemático: {ruta}, con su carpeta «Rules». "
                "Vuelva a instalar ImaBraille.", ruta=ruta))
        self._hilo = ThreadPoolExecutor(max_workers=1, thread_name_prefix="mathcat")
        try:
            self._modulo = self._hilo.submit(_iniciar, ruta, carpeta / "Rules").result()
        except BaseException as error:  # un fallo interno de Rust no deriva de Exception
            self._hilo.shutdown(wait=False)
            if isinstance(error, KeyboardInterrupt):
                raise
            raise ErrorMatematicas(M_(
                "No se puede iniciar la biblioteca de braille matemático {ruta}. Vuelva a "
                "instalar ImaBraille. Detalle: {detalle}", ruta=ruta, detalle=_detalle(error)
            )) from error

    def braille(self, mathml: str) -> str:
        """Braille Unicode de la fórmula."""
        try:
            return self._hilo.submit(self._traducir, mathml).result()
        except BaseException as error:
            if isinstance(error, KeyboardInterrupt):
                raise
            raise ErrorMatematicas(M_(
                "No se puede escribir la fórmula en braille. Revise que esté completa. "
                "Detalle: {detalle}", detalle=_detalle(error))) from error

    def _traducir(self, mathml: str) -> str:
        self._modulo.SetMathML(mathml)
        return self._modulo.GetBraille("")


def _iniciar(ruta: Path, reglas: Path) -> ModuleType:
    especificacion = importlib.util.spec_from_file_location(MODULO, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    modulo.SetRulesDir(str(reglas))
    for nombre, valor in _PREFERENCIAS.items():
        modulo.SetPreference(nombre, valor)
    return modulo


def _detalle(error: BaseException) -> str:
    """Primera línea del error, sin el volcado del MathML que añade MathCAT."""
    return (str(error).strip().splitlines() or [type(error).__name__])[0]


_cargar = cache(_MathCAT)


class MotorCMU:
    """Traduce fórmulas a CMU. La biblioteca se carga una sola vez por programa."""

    def __init__(self, carpeta: Path = CARPETA) -> None:
        self._mathcat = _cargar(carpeta)

    def mathml_a_braille(self, mathml: str) -> list[int]:
        """Máscaras de una fórmula en MathML de presentación."""
        try:
            return desde_unicode(self._mathcat.braille(mathml))
        except CeldaNoValida as error:
            raise ErrorMatematicas(M_(
                "La fórmula tiene un signo sin equivalente en braille de 6 puntos. "
                "Detalle: {detalle}", detalle=error)) from error

    def latex_a_braille(self, latex: str) -> list[int]:
        """Máscaras de una fórmula en LaTeX, sin los signos «$»."""
        if not latex.strip():
            raise ErrorMatematicas(M_("La fórmula está vacía. Escríbala en LaTeX."))
        try:
            mathml = convert(latex)
        except Exception as error:  # cada fallo de latex2mathml tiene su clase, sin base común
            raise ErrorMatematicas(M_(
                "«{latex}» no es una fórmula LaTeX válida. Revise las llaves y los paréntesis.",
                latex=latex)) from error
        desconocida = _ORDEN_DESCONOCIDA.search(mathml)
        if desconocida:
            raise ErrorMatematicas(M_(
                "No se conoce la orden «{orden}» de LaTeX. Revise cómo está escrita.",
                orden=desconocida[1]))
        return self.mathml_a_braille(mathml)

    def sympy_a_braille(self, expresion: Expr) -> list[int]:
        """Máscaras de una expresión, con los nombres de función en castellano."""
        return self.mathml_a_braille(f"<math>{sympy_a_mathml(expresion)}</math>")


@cache
def motor_disponible() -> bool:
    """Si se pueden escribir fórmulas en CMU. Se comprueba una sola vez por programa."""
    try:
        MotorCMU()
    except ErrorMatematicas:
        return False
    return True


def sympy_a_mathml(expresion: Expr) -> str:
    """MathML de presentación de una expresión, sin el elemento `math` que lo rodea."""
    # Una raíz de índice impar es una `Piecewise` cuyo último caso es la raíz sin más.
    sencilla = expresion.replace(Piecewise, lambda *casos: casos[-1][0])
    sencilla = sencilla.replace(lambda e: e.is_Mul and e.has(log), _con_base)
    mathml = _Escritor({"ln_notation": True}).doprint(sencilla)
    return mathml.replace(*_SENO)


class _Logaritmo(Function):
    """Logaritmo de su primer argumento en la base del segundo, que sympy no tiene."""


def _con_base(producto: Expr) -> Expr:
    """Escribe como un solo logaritmo el cociente ln(c)/ln(b) con el que lo calcula sympy."""
    negativo, arriba, abajo = separar_producto(producto)
    partes = sacar_logaritmo(arriba, abajo)
    if partes is None:
        return producto
    return Mul(-1 if negativo else 1, *arriba, *(d**-1 for d in abajo), _Logaritmo(*partes))


class _Escritor(MathMLPresentationPrinter):
    """El de sympy, con logaritmos en cualquier base."""

    def _print__Logaritmo(self, logaritmo: Expr) -> object:
        de, base = logaritmo.args
        nombre, parentesis = self.dom.createElement("msub"), self.dom.createElement("mrow")
        nombre.appendChild(self._con_texto("mi", "log"))
        nombre.appendChild(self._print(base))
        for parte in (self._con_texto("mo", "("), self._print(de), self._con_texto("mo", ")")):
            parentesis.appendChild(parte)
        fila = self.dom.createElement("mrow")
        fila.appendChild(nombre)
        fila.appendChild(parentesis)
        return fila

    def _con_texto(self, etiqueta: str, texto: str) -> object:
        elemento = self.dom.createElement(etiqueta)
        elemento.appendChild(self.dom.createTextNode(texto))
        return elemento
