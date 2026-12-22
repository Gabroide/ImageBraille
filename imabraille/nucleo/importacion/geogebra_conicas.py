"""Cónicas de GeoGebra, dadas por su ecuación: tipo, centro o vértice, medidas y giro."""

import math

import numpy as np

from imabraille.nucleo.importacion.geogebra_expresiones import decimal
from imabraille.nucleo.importacion.geogebra_xml import SinSoporte

XY = tuple[float, float]

CERO = 1e-12


def texto_de(xy: XY) -> str:
    """El punto como lo escribe el usuario: «2; 3,5»."""
    return f"{decimal(xy[0])}; {decimal(xy[1])}"


def direccion(desde: XY, hasta: XY) -> float:
    """Grados desde la horizontal."""
    return math.degrees(math.atan2(hasta[1] - desde[1], hasta[0] - desde[0]))


def circunscrito(p: XY, q: XY, r: XY) -> tuple[XY, XY, XY]:
    """Centro del arco de `p` a `r` que pasa por `q`, y sus extremos en sentido antihorario."""
    u, v = np.subtract(q, p), np.subtract(r, p)
    doble = 2 * (u[0] * v[1] - u[1] * v[0])
    if abs(doble) < CERO:
        raise SinSoporte
    x = (v[1] * (u @ u) - u[1] * (v @ v)) / doble
    y = (u[0] * (v @ v) - v[0] * (u @ u)) / doble
    centro = (p[0] + x, p[1] + y)
    return (centro, p, r) if doble > 0 else (centro, r, p)


def clasificar(m: np.ndarray, lineal: np.ndarray, c: float) -> tuple[str, dict[str, object]]:
    """Forma y campos de la cónica xᵀ·m·x + 2·lineal·x + c = 0. El centro o el vértice, en (x, y)."""
    if not (np.isfinite(m).all() and np.isfinite(lineal).all() and math.isfinite(c)):
        raise SinSoporte
    tamano = np.abs(m).max()
    if tamano < CERO:
        raise SinSoporte
    m, lineal, c = m / tamano, lineal / tamano, c / tamano
    valores, ejes = np.linalg.eigh(m)
    if abs(valores[0] * valores[1]) < 1e-10:
        return _parabola(valores, ejes, lineal, c)
    centro = -np.linalg.solve(m, lineal)
    k = -(c + lineal @ centro)  # valores[0]·u² + valores[1]·v² = k
    if abs(k) < 1e-10 * max(1.0, abs(c)):  # un punto o dos rectas
        raise SinSoporte
    cuadrados = k / valores
    lugar = (float(centro[0]), float(centro[1]))
    if (cuadrados < 0).all():
        raise SinSoporte
    if math.isclose(*cuadrados, rel_tol=1e-9):
        return "circunferencia", {"centro": lugar, "radio": decimal(math.sqrt(cuadrados[0]))}
    primero = int(np.argmax(cuadrados))  # el mayor o, en la hipérbola, el que la corta
    a, b = (math.sqrt(abs(cuadrados[i])) for i in (primero, 1 - primero))
    eje = ejes[:, primero]
    giro = direccion((0.0, 0.0), (eje[0], eje[1])) % 180
    return ("elipse" if cuadrados.min() > 0 else "hiperbola"), {
        "centro": lugar, "semieje_a": decimal(a), "semieje_b": decimal(b), "giro": decimal(giro)}


def _parabola(
    valores: np.ndarray, ejes: np.ndarray, lineal: np.ndarray, c: float
) -> tuple[str, dict[str, object]]:
    """λ·v² + 2·p·u + 2·q·v + c = 0, con u a lo largo del eje de simetría."""
    curvo = int(np.argmax(np.abs(valores)))
    u, v, curvatura = ejes[:, 1 - curvo], ejes[:, curvo], valores[curvo]
    p, q = lineal @ u, lineal @ v
    if abs(p) < 1e-10:  # rectas paralelas
        raise SinSoporte
    en_v = -q / curvatura
    vertice = (q**2 / curvatura - c) / (2 * p) * u + en_v * v
    foco = vertice - p / (2 * curvatura) * u
    return "parabola", {
        "vertice": (float(vertice[0]), float(vertice[1])), "foco": texto_de((foco[0], foco[1]))}
