"""Apartados del estudio a partir de los segmentos y nodos ya calculados."""

import math
from collections.abc import Callable, Iterable

from .numerico import cotas_cerca, funcion_numerica
from .numeros import CERO, Valor, mismo, valor_aproximado
from .resultados import (
    Alcance, Asintota, AsintotaVertical, Derivabilidad, Discontinuidad, ExtremoAbsoluto,
    ExtremoRelativo, Intervalo, Punto, Signo, TipoDiscontinuidad, Zona,
)
from .segmentos import Nodo, Segmento
from .simbolico import Calculo


def unir(intervalos: Iterable[Intervalo]) -> tuple[Intervalo, ...]:
    """Unión de intervalos, en orden y sin solapes."""
    unidos: list[Intervalo] = []
    orden = sorted(intervalos, key=lambda i: (i.inferior.aproximado, i.superior.aproximado))
    for nuevo in orden:
        if unidos:
            previo = unidos[-1]
            toca = mismo(previo.superior, nuevo.inferior)
            if toca and (previo.incluye_superior or nuevo.incluye_inferior) or (
                not toca and nuevo.inferior.aproximado < previo.superior.aproximado
            ) or mismo(previo.inferior, nuevo.inferior) and not _es_punto(previo):
                unidos[-1] = _fundir(previo, nuevo)
                continue
        unidos.append(nuevo)
    return tuple(unidos)


def _es_punto(i: Intervalo) -> bool:
    return mismo(i.inferior, i.superior)


def _fundir(a: Intervalo, b: Intervalo) -> Intervalo:
    """Intervalo que cubre los dos; en cada extremo común queda el valor exacto."""
    inferior, con_inferior = a.inferior, a.incluye_inferior
    if mismo(a.inferior, b.inferior):
        inferior = a.inferior if a.inferior.es_exacto else b.inferior
        con_inferior = a.incluye_inferior or b.incluye_inferior
    if mismo(a.superior, b.superior):
        superior = a.superior if a.superior.es_exacto else b.superior
        con_superior = a.incluye_superior or b.incluye_superior
    else:
        mayor = a if a.superior.aproximado > b.superior.aproximado else b
        superior, con_superior = mayor.superior, mayor.incluye_superior
    return Intervalo(inferior, superior, con_inferior, con_superior)


def dominio_de(segmentos: list[Segmento], nodos: list[Nodo]) -> tuple[Intervalo, ...]:
    """Segmentos y puntos donde la función está definida."""
    zonas = [Intervalo(s.inferior, s.superior) for s in segmentos if s.en_dominio]
    return unir(zonas + [Intervalo(n.x, n.x, True, True) for n in nodos if n.valor is not None])


def zonas(
    segmentos: list[Segmento], nodos: list[Nodo],
    clase: Callable[[Segmento], Signo], une: Callable[[Nodo], bool],
) -> tuple[Zona, ...]:
    """Segmentos con su clase; los seguidos de igual clase se juntan si el nodo los `une`."""
    uniones = {n.x.aproximado for n in nodos if une(n)}
    resultado: list[Zona] = []
    for s in (s for s in segmentos if s.estudiado):
        previa = resultado[-1] if resultado else None
        if (
            previa and previa.clase == clase(s) and s.inferior.aproximado in uniones
            and previa.intervalo.superior.aproximado == s.inferior.aproximado
        ):
            s_inferior = previa.intervalo.inferior
            resultado[-1] = Zona(Intervalo(s_inferior, s.superior), clase(s))
        else:
            resultado.append(Zona(Intervalo(s.inferior, s.superior), clase(s)))
    return tuple(resultado)


def es_continua(n: Nodo) -> bool:
    """Si f está definida en el punto y coincide con los límites de los lados que hay."""
    return n.valor is not None and all(
        limite is not None and mismo(limite, n.valor)
        for lado, limite in ((n.izquierda, n.limite_izquierda), (n.derecha, n.limite_derecha))
        if lado is not None
    )


def discontinuidad(n: Nodo) -> Discontinuidad | None:
    """Discontinuidad en el punto, o None si es continua o es el infinito."""
    if any(s is not None and not s.en_dominio for s in (n.izquierda, n.derecha)):
        return None  # borde de la parte estudiada: no se sabe qué hay al otro lado
    lados = [
        limite for lado, limite in (
            (n.izquierda, n.limite_izquierda), (n.derecha, n.limite_derecha)
        ) if lado is not None
    ]
    if n.x.es_infinito or not lados or es_continua(n):
        return None
    if len(lados) == 1:
        tipo = TipoDiscontinuidad.EXTREMO
    elif None in lados:
        tipo = TipoDiscontinuidad.SIN_LIMITE
    elif any(limite.es_infinito for limite in lados):
        tipo = TipoDiscontinuidad.INFINITA
    elif mismo(*lados):
        tipo = TipoDiscontinuidad.EVITABLE
    else:
        tipo = TipoDiscontinuidad.SALTO
    return Discontinuidad(n.x, tipo, n.limite_izquierda, n.limite_derecha, n.valor)


def derivabilidad(n: Nodo, calculo: Calculo) -> Derivabilidad:
    """Derivadas laterales; la de un lado solo existe si f es continua por ese lado."""
    def lateral(lado: Segmento | None, limite: Valor | None, x: Valor, sentido: int):
        if lado is None or n.valor is None or limite is None or not mismo(limite, n.valor):
            return None
        return calculo.limite(lado.f1, x, sentido)

    izquierda = lateral(n.izquierda, n.limite_izquierda, n.x_izquierda, -1)
    derecha = lateral(n.derecha, n.limite_derecha, n.x_derecha, 1)
    derivable = (
        izquierda is not None and derecha is not None
        and not izquierda.es_infinito and mismo(izquierda, derecha)
    )
    return Derivabilidad(n.x, izquierda, derecha, derivable)


def extremo_relativo(n: Nodo) -> ExtremoRelativo | None:
    """Máximo o mínimo local en un punto con función a los dos lados.

    Si por un lado la función es constante, basta con el otro.
    """
    if n.valor is None or n.izquierda is None or n.derecha is None:
        return None
    if not (n.izquierda.estudiado and n.derecha.estudiado):
        return None
    comparaciones = {
        _comparar(n.valor, n.limite_izquierda, -n.izquierda.tendencia),
        _comparar(n.valor, n.limite_derecha, n.derecha.tendencia),
    } - {0}
    if len(comparaciones) != 1 or None in comparaciones:
        return None
    return ExtremoRelativo(Punto(n.x, n.valor), comparaciones == {-1})


def _comparar(valor: Valor, limite: Valor | None, al_alejarse: int) -> int | None:
    """1 si junto al punto la función es mayor que `valor`, −1 si es menor."""
    if limite is None:
        return None
    if mismo(valor, limite):
        return al_alejarse
    return 1 if limite.aproximado > valor.aproximado else -1


def es_inflexion(n: Nodo, derivable: Callable[[Nodo], bool]) -> bool:
    """Cambio de curvatura en un punto con tangente, aunque sea vertical."""
    if n.izquierda is None or n.derecha is None or not es_continua(n):
        return False
    if not (n.izquierda.estudiado and n.derecha.estudiado):
        return False
    return n.izquierda.curvatura * n.derecha.curvatura < 0 and derivable(n)


def cotas(s: Segmento, nodos: dict[float, Nodo]) -> list[Valor]:
    """Valores entre los que se mueve f al acercarse a cada extremo del segmento."""
    resultado: list[Valor] = []
    for x, lado in ((s.inferior, 1), (s.superior, -1)):
        nodo = nodos.get(x.aproximado)
        limite = None
        if nodo is not None:
            limite = nodo.limite_derecha if lado == 1 else nodo.limite_izquierda
        if limite is not None:
            resultado.append(limite)
            continue
        cerca = cotas_cerca(funcion_numerica(s.f), x.aproximado, lado)
        resultado += [valor_aproximado(v) for v in cerca or ()]
    return resultado


def extremo_absoluto(
    recorrido: tuple[Intervalo, ...], nodos: list[Nodo], segmentos: list[Segmento], signo: int
) -> ExtremoAbsoluto | None:
    """Máximo (signo 1) o mínimo (−1), o la cota que no se alcanza."""
    if not recorrido:
        return None
    zona = recorrido[-1] if signo > 0 else recorrido[0]
    valor = zona.superior if signo > 0 else zona.inferior
    if valor.es_infinito:
        return ExtremoAbsoluto(valor, Alcance.NO_ACOTADA)
    if not (zona.incluye_superior if signo > 0 else zona.incluye_inferior):
        return ExtremoAbsoluto(valor, Alcance.NO_ALCANZADO)
    puntos = [n.x for n in nodos if n.valor is not None and mismo(n.valor, valor)]
    llanos = [
        Intervalo(s.inferior, s.superior) for s in segmentos
        if s.estudiado and s.tendencia == 0 and _vale(s, valor)
    ]
    donde = unir(llanos + [Intervalo(x, x, True, True) for x in puntos])
    puntos = tuple(i.inferior for i in donde if _es_punto(i))
    llanos = tuple(i for i in donde if not _es_punto(i))
    return ExtremoAbsoluto(valor, Alcance.ALCANZADO, puntos, llanos)


def _vale(s: Segmento, valor: Valor) -> bool:
    """Si el segmento, constante, tiene ese valor."""
    medio = s.inferior if s.superior.es_infinito else s.superior
    x = 0.0 if medio.es_infinito else medio.aproximado
    if not (s.superior.es_infinito or s.inferior.es_infinito):
        x = (s.inferior.aproximado + s.superior.aproximado) / 2
    elif not medio.es_infinito:
        x += 1.0 if s.superior.es_infinito else -1.0
    return mismo(valor_aproximado(float(funcion_numerica(s.f)(x))), valor)


def asintota_vertical(n: Nodo) -> AsintotaVertical | None:
    """Recta vertical si algún límite lateral es infinito."""
    limites = n.limite_izquierda, n.limite_derecha
    if n.x.es_infinito or not any(v is not None and v.es_infinito for v in limites):
        return None
    return AsintotaVertical(n.x, *limites)


def asintotas_en_infinito(nodos: list[Nodo], calculo: Calculo) -> tuple[Asintota, ...]:
    """Horizontales y oblicuas. Una recta no es asíntota de sí misma."""
    halladas: dict[int, tuple[Valor, Valor]] = {}
    for n in nodos:
        if not n.x.es_infinito:
            continue
        lado = int(math.copysign(1, n.x.aproximado))
        s, limite = (n.derecha, n.limite_derecha) if lado < 0 else (
            n.izquierda, n.limite_izquierda
        )
        if s is None or not s.en_dominio or (s.estudiado and s.curvatura == 0):
            continue
        recta = _recta(s, n.x, limite, calculo)
        if recta is not None:
            halladas[lado] = recta
    if len(halladas) == 2 and all(map(mismo, halladas[-1], halladas[1])):
        return (Asintota(*halladas[-1], True, True),)
    return tuple(Asintota(*recta, lado < 0, lado > 0) for lado, recta in halladas.items())


def _recta(
    s: Segmento, x: Valor, limite: Valor | None, calculo: Calculo
) -> tuple[Valor, Valor] | None:
    if limite is not None and not limite.es_infinito:
        return CERO, limite
    variable = next(iter(s.f.free_symbols), None)
    if variable is None:
        return None
    pendiente = calculo.limite(s.f / variable, x, 1)
    if pendiente is None or pendiente.es_infinito or mismo(pendiente, CERO):
        return None
    if pendiente.exacto is None:
        return None
    ordenada = calculo.limite(s.f - pendiente.exacto * variable, x, 1)
    return None if ordenada is None or ordenada.es_infinito else (pendiente, ordenada)
