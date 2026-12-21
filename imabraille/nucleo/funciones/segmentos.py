"""División de un tramo en segmentos donde no cambian el signo, la monotonía ni la curvatura."""

from dataclasses import dataclass, field, replace

import numpy as np
from sympy import Expr, cos, diff, sin, tan

from .modelo import Tramo
from .numerico import RADIO, ceros_por_signo, funcion_numerica, muestrear
from .numeros import Valor, mismo, valor_aproximado, valor_exacto
from .operaciones import X
from .restricciones import Condicion, rama, restricciones
from .resultados import Apartado, Intervalo, Repeticion
from .simbolico import Calculo, Ceros, ordenar, repite

MAX_PUNTOS = 100  # con más, solo se estudia la parte donde caben
_INTENTOS = 4


@dataclass(frozen=True)
class Segmento:
    """Intervalo abierto con la función (sin valores absolutos), sus derivadas y sus signos.

    Si no está `estudiado`, los signos no valen; puede que no esté entero en el dominio.
    """

    inferior: Valor
    superior: Valor
    f: Expr
    f1: Expr
    f2: Expr
    signo: int = 0
    tendencia: int = 0
    curvatura: int = 0
    estudiado: bool = True
    en_dominio: bool = True


@dataclass(frozen=True)
class Nodo:
    """Punto entre segmentos; un lado es None si ahí no hay función.

    `x_izquierda` y `x_derecha` son el punto donde acaba cada segmento: en una función
    periódica puede estar un periodo más allá. En un nodo `suave`, f es derivable.
    """

    x: Valor
    valor: Valor | None
    izquierda: Segmento | None
    derecha: Segmento | None
    limite_izquierda: Valor | None
    limite_derecha: Valor | None
    x_izquierda: Valor
    x_derecha: Valor
    suave: bool = False


@dataclass
class TramoEstudiado:
    """Segmentos y nodos de un tramo, de izquierda a derecha."""

    segmentos: list[Segmento] = field(default_factory=list)
    nodos: list[Nodo] = field(default_factory=list)
    repeticion: Repeticion | None = None
    aproximados: set[Apartado] = field(default_factory=set)


class _Analisis:
    """Estudio de un tramo: ventana, cortes del dominio y segmentos."""

    def __init__(self, tramo: Tramo, calculo: Calculo) -> None:
        self.f = tramo.expresion
        self.tramo = tramo
        self.calculo = calculo
        self.condiciones, self.angulosos = restricciones(self.f)
        self.salida = TramoEstudiado()
        self.inferior = valor_exacto(tramo.inferior.valor)
        self.superior = valor_exacto(tramo.superior.valor)
        self.oscila = False

    def analizar(self) -> TramoEstudiado:
        a, b = self._ventana()
        cortes, completo = self._cortes(a, b)
        c, d = a, b
        if not completo:
            for _ in range(_INTENTOS):
                puntos = cortes + self._cambios(c, d) if self.oscila else cortes
                c, d, cabe = _acotar(ordenar([*puntos]), c, d, self.oscila)
                if cabe:
                    break
                cortes, _ = self._cortes(c, d)
        fuera = [v for v in cortes if not c.aproximado <= v.aproximado <= d.aproximado]
        seguro = Apartado.DOMINIO not in self.salida.aproximados and not fuera
        bordes = ordenar([c, *cortes, d])
        bordes = tuple(v for v in bordes if c.aproximado <= v.aproximado <= d.aproximado)
        suaves: set[float] = set()
        if c is not a:
            self._sin_estudiar(a, c, self.f, seguro)
        for p, q in zip(bordes, bordes[1:]):
            suaves |= self._pieza(p, q)
        if d is not b:
            self._sin_estudiar(d, b, self.f, seguro)
        self._crear_nodos(a, b, bordes, suaves)
        self._enlazar_periodo()
        return self.salida

    def _ventana(self) -> tuple[Valor, Valor]:
        """El tramo entero o, si es infinito y la función se repite, un periodo."""
        a, b = self.inferior, self.superior
        if not (a.es_infinito or b.es_infinito) or not self.f.has(sin, cos, tan):
            return a, b
        periodo = self.calculo.periodo(self.f)
        if periodo is None or not periodo.es_exacto or not all(
            repite(c.periodica, periodo.aproximado) for c in self.condiciones
        ):
            self.oscila = True
            return a, b
        izquierda, derecha = a.es_infinito, b.es_infinito
        t = periodo.exacto
        if izquierda and derecha:
            # Si hay cortes en el dominio, el periodo empieza en uno de ellos.
            cortes, _ = self._cortes(valor_exacto(-t), periodo, solo_dominio=True)
            exactos = [v for v in cortes if v.es_exacto and v.aproximado >= 0]
            b = exactos[-1] if exactos else periodo
            a = valor_exacto(b.exacto - t)
        elif derecha and a.es_exacto:
            b = valor_exacto(a.exacto + t)
        elif izquierda and b.es_exacto:
            a = valor_exacto(b.exacto - t)
        else:
            self.oscila = True
            return a, b
        base = Intervalo(a, b, True, True)
        self.salida.repeticion = Repeticion(periodo, base, izquierda, derecha)
        return a, b

    def _cortes(
        self, a: Valor, b: Valor, solo_dominio: bool = False
    ) -> tuple[tuple[Valor, ...], bool]:
        """Puntos donde puede cambiar el dominio o haber un ángulo, y si están todos."""
        hallados = [self.calculo.ceros(c.expresion, a, b, True) for c in self.condiciones]
        self._anotar(hallados, Apartado.DOMINIO)
        if not solo_dominio:
            angulos = [self.calculo.ceros(g, a, b, True) for g in self.angulosos]
            self._anotar(angulos, Apartado.MONOTONIA, Apartado.CURVATURA)
            hallados += angulos
        return _reunir(hallados), all(h.completo for h in hallados)

    def _cambios(self, a: Valor, b: Valor) -> tuple[Valor, ...]:
        """Ceros aproximados de f, f′ y f″, para saber hasta dónde cabe el estudio."""
        f1 = diff(self.f, X)
        xs = muestrear(a.aproximado, b.aproximado)
        ceros = (ceros_por_signo(funcion_numerica(g), xs) for g in (self.f, f1, diff(f1, X)))
        return tuple(valor_aproximado(float(v)) for g in ceros for v in g)

    def _anotar(self, hallados: list[Ceros], *apartados: Apartado) -> None:
        if not all(h.completo for h in hallados):
            self.salida.aproximados.update(apartados)

    def _pieza(self, p: Valor, q: Valor) -> set[float]:
        """Segmentos entre dos cortes seguidos. Devuelve los puntos interiores que añade."""
        xs = muestrear(p.aproximado, q.aproximado, 60)
        if not all(c.cumple_entre(xs) for c in self.condiciones):
            return set()
        formulas = self.calculo.derivadas(rama(self.f, xs), p.aproximado, q.aproximado)
        c, d = p, q
        hallados = [self.calculo.ceros(g, p, q) for g in formulas]
        for h, apartado in zip(
            hallados, (Apartado.RAICES, Apartado.MONOTONIA, Apartado.CURVATURA)
        ):
            self._anotar([h], apartado)
        if not all(h.completo for h in hallados):
            for _ in range(_INTENTOS):
                c, d, cabe = _acotar(_reunir(hallados), c, d, self.oscila)
                if cabe:
                    break
                hallados = [self.calculo.ceros(g, c, d) for g in formulas]
        if c is not p:
            self._sin_estudiar(p, c, formulas[0])
        puntos = ordenar([c, *_reunir(hallados), d])
        puntos = tuple(v for v in puntos if c.aproximado <= v.aproximado <= d.aproximado)
        for inferior, superior in zip(puntos, puntos[1:]):
            xs = muestrear(inferior.aproximado, superior.aproximado, 60)
            self.salida.segmentos.append(
                Segmento(inferior, superior, *formulas, *(_signo(g, xs) for g in formulas))
            )
        if d is not q:
            self._sin_estudiar(d, q, formulas[0])
        return {v.aproximado for v in puntos if v is not p and v is not q}

    def _sin_estudiar(self, a: Valor, b: Valor, f: Expr, en_dominio: bool = True) -> None:
        f1 = diff(f, X)
        self.salida.segmentos.append(
            Segmento(a, b, f, f1, diff(f1, X), estudiado=False, en_dominio=en_dominio)
        )

    def _crear_nodos(
        self, a: Valor, b: Valor, bordes: tuple[Valor, ...], suaves: set[float]
    ) -> None:
        segmentos = self.salida.segmentos
        acaba = {s.superior.aproximado: s for s in segmentos}
        empieza = {s.inferior.aproximado: s for s in segmentos}
        extremos = [v for s in segmentos for v in (s.inferior, s.superior)]
        for x in ordenar([a, *bordes, b, *extremos]):
            valor = self._valor(x)
            lados = acaba.get(x.aproximado), empieza.get(x.aproximado)
            limites = [
                None if s is None or not s.en_dominio
                else valor if valor is not None  # es continua en su dominio
                else self.calculo.limite(s.f, x, lado)
                for s, lado in zip(lados, (-1, 1))
            ]
            self.salida.nodos.append(
                Nodo(x, valor, *lados, *limites, x, x, suave=x.aproximado in suaves)
            )

    def _valor(self, x: Valor) -> Valor | None:
        """f(x) si el punto está en el tramo y en el dominio."""
        if x.es_infinito:
            return None
        if mismo(x, self.inferior) and not self.tramo.inferior.incluido:
            return None
        if mismo(x, self.superior) and not self.tramo.superior.incluido:
            return None
        return valor_en(self.f, self.condiciones, x, self.calculo)

    def _enlazar_periodo(self) -> None:
        """Une el final del periodo con el principio."""
        repeticion, nodos = self.salida.repeticion, self.salida.nodos
        if repeticion is None or len(nodos) < 2:
            return
        primero, ultimo = nodos[0], nodos[-1]
        if repeticion.hacia_izquierda:
            nodos[0] = replace(
                primero, izquierda=ultimo.izquierda, limite_izquierda=ultimo.limite_izquierda,
                x_izquierda=ultimo.x,
            )
        if repeticion.hacia_derecha:
            nodos[-1] = replace(
                ultimo, derecha=primero.derecha, limite_derecha=primero.limite_derecha,
                x_derecha=primero.x,
            )
        if repeticion.hacia_izquierda and repeticion.hacia_derecha:
            nodos.pop()  # es el mismo punto que el primero


def estudiar_tramo(tramo: Tramo, calculo: Calculo) -> TramoEstudiado:
    """Divide el tramo y calcula los valores y límites en cada punto de división."""
    return _Analisis(tramo, calculo).analizar()


def valor_en(
    f: Expr, condiciones: list[Condicion], x: Valor, calculo: Calculo
) -> Valor | None:
    """f(x), o None si x no está en el dominio de la expresión."""
    if not all(c.cumple_en(x) for c in condiciones):
        return None
    return calculo.valor(f, x)


def _signo(g: Expr, xs: np.ndarray) -> int:
    """Signo que g mantiene en las muestras."""
    if not g.has(X):
        return int(np.sign(float(g)))
    valores = funcion_numerica(g)(xs)
    valores = valores[~np.isnan(valores)]
    if not valores.size or np.abs(valores).max() < 1e-11:
        return 0
    return int(np.sign(np.sign(valores).sum()))


def _reunir(hallados: list[Ceros]) -> tuple[Valor, ...]:
    return ordenar([v for h in hallados for v in h.valores])


def _acotar(
    puntos: tuple[Valor, ...], a: Valor, b: Valor, oscila: bool
) -> tuple[Valor, Valor, bool]:
    """Recorta [a, b] para que quepan los puntos. El tercer valor indica si ya cabían.

    Se eligen puntos seguidos de tamaño cercano a 1: lejos del 0 si ahí se acumulan, y cerca si
    siguen hasta el infinito. Con `oscila`, los extremos infinitos siempre se recortan.
    """
    if len(puntos) > MAX_PUNTOS:
        tamanos = np.abs(np.log10([abs(v.aproximado) or 1.0 for v in puntos]))
        sumas = np.convolve(tamanos, np.ones(MAX_PUNTOS), "valid")
        i = int(sumas.argmin())
        j = i + MAX_PUNTOS - 1
        return (puntos[i] if i else a), (puntos[j] if j < len(puntos) - 1 else b), False
    if oscila and a.es_infinito:
        a = valor_aproximado(-RADIO if b.aproximado > -RADIO / 2 else b.aproximado - RADIO)
    if oscila and b.es_infinito:
        b = valor_aproximado(RADIO if a.aproximado < RADIO / 2 else a.aproximado + RADIO)
    return a, b, True
