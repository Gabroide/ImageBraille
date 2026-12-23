"""Expresiones, números, tramos y funciones con palabras en lugar de signos."""

from collections.abc import Sequence

from sympy import Abs, E, Expr, Integer, Mul, Piecewise, cos, exp, log, pi, sin, tan

from imabraille.i18n import CASTELLANO, Contenido

from .modelo import Funcion, Limite, Tramo
from .numeros import Valor, escribir_aproximado, escribir_exacto
from .operaciones import X
from .textos import texto

_FUNCIONES = {
    sin: "seno", cos: "coseno", tan: "tangente", log: "neperiano", Abs: "valor_absoluto",
}
_POTENCIAS = {2: "cuadrado", 3: "cubo"}
_MAX_RAIZ_CON_NOMBRE = 5


def describir_funcion(funcion: Funcion, idioma: Contenido = CASTELLANO) -> str:
    """Una línea por tramo, de izquierda a derecha."""
    return "\n".join(describir_tramo(t, funcion.nombre, idioma) for t in funcion.tramos)


def describir_tramo(
    tramo: Tramo, nombre: str = "f", idioma: Contenido = CASTELLANO
) -> str:
    """Por ejemplo, «f de x igual a x al cuadrado menos 4, para x menor que 0»."""
    formula = describir_expresion(tramo.expresion, idioma)
    frase = texto("igual", idioma, nombre=nombre, formula=formula)
    condicion = describir_condicion(tramo, idioma)
    return texto("para_x", idioma, formula=frase, condicion=condicion) if condicion else frase


def describir_condicion(tramo: Tramo, idioma: Contenido) -> str:
    """Los valores de x del tramo, «mayor que 0 y menor que 2»; vacío si son todos."""
    return texto("y", idioma).join(
        _condicion(limite, sentido, idioma)
        for limite, sentido in ((tramo.inferior, "mayor"), (tramo.superior, "menor"))
        if not limite.valor.is_infinite)


def _condicion(limite: Limite, sentido: str, idioma: Contenido) -> str:
    clave = f"{sentido}_igual" if limite.incluido else sentido
    return texto(clave, idioma, n=describir_expresion(limite.valor, idioma))


def describir_expresion(expresion: Expr, idioma: Contenido = CASTELLANO) -> str:
    """Expresión con palabras; los paréntesis necesarios se dicen."""
    return _Redactor(idioma).expresion(expresion)


def describir_decimal(numero: float, idioma: Contenido) -> str:
    """Número finito con 3 decimales como máximo y el signo con palabras."""
    mantisa, _, exponente = escribir_aproximado(abs(numero)).partition("·10^")
    escrito = mantisa
    if exponente:
        potencia = f"10 {texto('elevado', idioma)} {describir_decimal(int(exponente), idioma)}"
        escrito = f"{mantisa} {texto('por', idioma)} {potencia}"
    return f"{texto('menos', idioma)} {escrito}" if numero < 0 and mantisa != "0" else escrito


def describir_valor(valor: Valor, idioma: Contenido) -> str:
    """Por ejemplo «menos 2», «3 partido por 4 (0,75)» o «aproximadamente 0,739»."""
    if valor.es_infinito:
        signo = texto("mas" if valor.aproximado > 0 else "menos", idioma)
        return f"{signo} {texto('infinito', idioma)}"
    decimal = describir_decimal(valor.aproximado, idioma)
    if valor.exacto is None or escribir_exacto(valor.exacto) is None:
        return texto("aproximado", idioma, n=decimal)
    exacto = describir_expresion(valor.exacto, idioma)
    if valor.exacto.is_Integer:
        return exacto
    if not (valor.exacto.is_Rational and (valor.exacto * 1000).is_Integer):
        decimal = texto("aproximado", idioma, n=decimal)
    return f"{exacto} ({decimal})"


def enumerar(partes: Sequence[str], idioma: Contenido) -> str:
    """«a», «a y b» o «a, b y c»."""
    inicio = [", ".join(partes[:-1])] if partes[:-1] else []
    return texto("y", idioma).join([*inicio, *partes[-1:]])


class _Redactor:
    """Escribe expresiones en un idioma."""

    def __init__(self, idioma: Contenido) -> None:
        self._idioma = idioma

    def _t(self, clave: str, **datos: object) -> str:
        return texto(clave, self._idioma, **datos)

    def expresion(self, expresion: Expr) -> str:
        if expresion.is_Integer and expresion >= 0:
            return str(expresion)
        if expresion.is_Add:
            return self._suma(expresion)
        if expresion.is_Mul or expresion.is_Rational or es_divisor(expresion):
            return self._producto(expresion)
        if isinstance(expresion, Piecewise):  # raíz de índice impar: el último caso es x ≥ 0
            return self.expresion(expresion.args[-1].expr)
        if expresion.is_Pow:
            return self._potencia(expresion.base, expresion.exp)
        if isinstance(expresion, exp):
            return self._potencia(E, expresion.args[0])
        if expresion in (X, pi, E):
            return {X: "x", pi: "pi", E: "e"}[expresion]
        return f"{self._t(_FUNCIONES[expresion.func])} {self._agrupar(expresion.args[0])}"

    def _suma(self, suma: Expr) -> str:
        """Términos en orden de grado, unidos con «más» o «menos»."""
        frase = ""
        for termino in suma.as_ordered_terms():
            parte = self._agrupar(termino) if termino.is_Add else self.expresion(termino)
            if not frase:
                frase = parte
            elif parte.startswith(f"{self._t('menos')} "):
                frase += f" {parte}"
            else:
                frase += f" {self._t('mas')} {parte}"
        return frase

    def _producto(self, producto: Expr) -> str:
        """Signo, factores del numerador y, si los hay, «partido por» los del denominador."""
        negativo, arriba, abajo = separar_producto(producto)
        por = f" {self._t('por')} "
        logaritmo = sacar_logaritmo(arriba, abajo)
        factores = [self._factor(f) for f in arriba]
        if logaritmo is not None:
            de, base = map(self._agrupar, logaritmo)
            factores.append(self._t("logaritmo", base=base, de=de))
        numerador = por.join(factores) or "1"
        frase = f"{self._t('menos')} {numerador}" if negativo else numerador
        if not abajo:
            return frase
        if len(abajo) == 1:
            return f"{frase} {self._t('partido')} {self._factor(abajo[0])}"
        divisor = self._t("parentesis", dentro=por.join(map(self._factor, abajo)))
        return f"{frase} {self._t('partido')} {divisor}"

    def _potencia(self, base: Expr, exponente: Expr) -> str:
        if exponente.is_Rational and exponente.p == 1 and exponente.q > 1:
            indice = exponente.q if exponente.q <= _MAX_RAIZ_CON_NOMBRE else "n"
            return f"{self._t(f'raiz_{indice}', n=exponente.q)} {self._agrupar(base)}"
        if exponente in _POTENCIAS:
            return f"{self._agrupar(base)} {self._t(_POTENCIAS[exponente])}"
        return f"{self._agrupar(base)} {self._t('elevado')} {self._agrupar(exponente)}"

    def _factor(self, expresion: Expr) -> str:
        """Factor de un producto: con paréntesis las sumas, los productos y los cocientes."""
        if expresion.is_Add or expresion.is_Mul or es_divisor(expresion):
            return self._t("parentesis", dentro=self.expresion(expresion))
        return self.expresion(expresion)

    def _agrupar(self, expresion: Expr) -> str:
        """Con paréntesis, salvo que sea x, una constante o un entero no negativo."""
        frase = self.expresion(expresion)
        simple = expresion in (X, pi, E) or (expresion.is_Integer and expresion >= 0)
        return frase if simple else self._t("parentesis", dentro=frase)


def separar_producto(producto: Expr) -> tuple[bool, list[Expr], list[Expr]]:
    """Si es negativo, factores del numerador y factores del denominador."""
    negativo = False
    arriba: list[Expr] = []
    abajo: list[Expr] = []
    for factor in Mul.make_args(producto):
        if factor.is_Rational:
            negativo ^= bool(factor < 0)
            arriba += [Integer(abs(factor.p))] if abs(factor.p) != 1 else []
            abajo += [Integer(factor.q)] if factor.q != 1 else []
        elif es_divisor(factor):
            abajo.append(factor.base**-factor.exp)
        else:
            arriba.append(factor)
    return negativo, arriba, abajo


def sacar_logaritmo(arriba: list[Expr], abajo: list[Expr]) -> tuple[Expr, Expr] | None:
    """Saca de las listas el cociente ln(c)/ln(b), si lo hay, y devuelve c y la base b."""
    for factor in arriba:
        for divisor in abajo:
            if isinstance(factor, log) and isinstance(divisor, log) and not divisor.has(X):
                arriba.remove(factor)
                abajo.remove(divisor)
                return factor.args[0], divisor.args[0]
    return None


def es_divisor(expresion: Expr) -> bool:
    """Si es una potencia de exponente negativo, que se escribe dividiendo."""
    return bool(expresion.is_Pow and expresion.exp.is_Rational and expresion.exp < 0)
