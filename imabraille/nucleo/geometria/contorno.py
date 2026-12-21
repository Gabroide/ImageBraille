"""Ángulos interiores y cruces del contorno de un polígono."""

from collections.abc import Sequence

from sympy import Expr

from imabraille.i18n import M_
from .exactos import ErrorGeometria, Vector, angulo_entre, cruz, es_cero, reducir


def interiores(lados: Sequence[Vector], sentido: int) -> tuple[Expr, ...]:
    """Ángulo interior en el comienzo de cada lado; pasa de 180 en los vértices entrantes."""
    angulos = []
    for i, lado in enumerate(lados):
        anterior = (-lados[i - 1][0], -lados[i - 1][1])
        grados = angulo_entre(lado, anterior)
        entrante = float(cruz(lado, anterior)) * sentido < 0 and not es_cero(grados - 180, 180)
        angulos.append(reducir(360 - grados) if entrante else grados)
    return tuple(angulos)


def comprobar_cruces(puntos: list[tuple[float, float]]) -> None:
    """Los lados que no son seguidos no pueden tocarse, ni los seguidos volver hacia atrás."""
    def giro(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    n = len(puntos)
    lados = [(p, puntos[(i + 1) % n]) for i, p in enumerate(puntos)]
    for i, (a, b) in enumerate(lados):
        c = lados[(i + 1) % n][1]
        atras = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) < 0
        cruzados = atras and abs(giro(a, b, c)) < 1e-12 * max(abs(v) for p in puntos for v in p) ** 2
        for j in range(i + 2, n - (i == 0)):
            p, q = lados[j]
            cajas = all(
                max(min(a[k], b[k]), min(p[k], q[k])) <= min(max(a[k], b[k]), max(p[k], q[k]))
                for k in (0, 1))
            cruzados |= (
                cajas and giro(a, b, p) * giro(a, b, q) <= 0 and giro(p, q, a) * giro(p, q, b) <= 0)
        if cruzados:
            raise ErrorGeometria(M_(
                "Los lados del polígono se cruzan: revise el orden de los vértices"))
