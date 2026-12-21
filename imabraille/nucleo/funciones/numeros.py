"""Números del estudio: valor exacto, si se conoce, y aproximado; y su escritura como texto."""

import math
import re
from dataclasses import dataclass

from sympy import ComplexRootOf, Expr, Integer, oo, sstr

from imabraille.i18n import M_

TOLERANCIA = 1e-9
TOLERANCIA_APROXIMADA = 1e-6
MAX_OPERACIONES = 12  # un exacto más largo no aporta nada y frena los cálculos siguientes
MAX_TEXTO_EXACTO = 20
MAX_TEXTO_FRACCION = 9


@dataclass(frozen=True)
class Valor:
    """Número real o ±∞. `exacto` es None si solo se conoce la aproximación."""

    aproximado: float
    exacto: Expr | None = None

    @property
    def es_exacto(self) -> bool:
        """Si se conoce el valor exacto."""
        return self.exacto is not None

    @property
    def es_infinito(self) -> bool:
        """Si es +∞ o −∞."""
        return math.isinf(self.aproximado)


CERO = Valor(0.0, Integer(0))
INFINITO = Valor(math.inf, oo)
MENOS_INFINITO = Valor(-math.inf, -oo)


def valor_exacto(expresion: Expr) -> Valor:
    """`Valor` de una constante. Si es muy larga, solo su aproximación."""
    if expresion in (oo, -oo):
        return INFINITO if expresion == oo else MENOS_INFINITO
    numero = complex(expresion.evalf(30))
    if abs(numero.imag) > 1e-20 * max(1.0, abs(numero.real)) or not math.isfinite(numero.real):
        raise ValueError(M_("No es un número real: {expresion}", expresion=expresion))
    if expresion.has(ComplexRootOf) or expresion.count_ops() > MAX_OPERACIONES:
        return valor_aproximado(numero.real)
    return Valor(numero.real, expresion)


def valor_aproximado(numero: float) -> Valor:
    """`Valor` sin exacto, sin el ruido de las últimas cifras. Los infinitos son exactos."""
    if math.isinf(numero):
        return INFINITO if numero > 0 else MENOS_INFINITO
    return Valor(0.0 if abs(numero) < 1e-12 else float(f"{numero:.14g}"))


def mismo(a: Valor, b: Valor) -> bool:
    """Si son el mismo número, con más margen cuando alguno es aproximado."""
    if a.es_infinito or b.es_infinito:
        return a.aproximado == b.aproximado
    margen = TOLERANCIA if a.es_exacto and b.es_exacto else TOLERANCIA_APROXIMADA
    escala = max(1.0, abs(a.aproximado), abs(b.aproximado))
    return abs(a.aproximado - b.aproximado) <= margen * escala


def escribir(valor: Valor) -> str:
    """Por ejemplo «-2», «3/4 = 0,75», «√2 ≈ 1,414», «≈ 0,739» o «+∞»."""
    if valor.es_infinito:
        return "+∞" if valor.aproximado > 0 else "-∞"
    exacto = None if valor.exacto is None else escribir_exacto(valor.exacto)
    aproximado = escribir_aproximado(valor.aproximado)
    if exacto is None:
        return f"≈ {aproximado}"
    if valor.exacto.is_Integer:
        return exacto
    decimal = valor.exacto.is_Rational and (valor.exacto * 1000).is_Integer
    return f"{exacto} {'=' if decimal else '≈'} {aproximado}"


def escribir_exacto(expresion: Expr) -> str | None:
    """Texto del número exacto, o None si no es corto."""
    if expresion.is_Integer:
        return str(expresion)
    texto = sstr(expresion)
    if expresion.is_Rational:
        return texto if len(texto) <= MAX_TEXTO_FRACCION else None
    texto = re.sub(r"sqrt\((\d+)\)", r"√\1", texto).replace("sqrt(", "√(")
    texto = re.sub(r"\bpi\b", "π", texto)
    texto = re.sub(r"\bexp\((\w+)\)", r"e^\1", texto).replace("exp(", "e^(")
    texto = re.sub(r"\bE\b", "e", texto).replace("log(", "ln(").replace("**", "^")
    texto = re.sub(r"(?<![\w^.√])(\d+)\*(?=[π√el])", r"\1", texto).replace("*", "·")
    conocida = set(re.findall(r"[^\W\d_]{2,}", texto)) <= {"ln"}  # no un arco tangente
    return texto if conocida and len(texto) <= MAX_TEXTO_EXACTO else None


def escribir_aproximado(numero: float) -> str:
    """Con coma y 3 decimales como máximo; los muy pequeños o grandes, con 3 cifras."""
    if numero and not 1e-3 <= abs(numero) < 1e12:
        mantisa, exponente = f"{numero:.2e}".split("e")
        return f"{_con_coma(mantisa)}·10^{int(exponente)}"
    return _con_coma(f"{numero:.3f}")


def _con_coma(texto: str) -> str:
    """Coma decimal, sin ceros finales ni «-0»."""
    texto = texto.rstrip("0").rstrip(".") if "." in texto else texto
    return "0" if texto == "-0" else texto.replace(".", ",")
