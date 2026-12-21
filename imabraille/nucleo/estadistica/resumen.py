"""Medidas de una serie, tablas de frecuencias e intervalos de un histograma."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .datos import Datos, ErrorEstadistica, Serie

from imabraille.i18n import M_

MAX_INTERVALOS = 1000


@dataclass(frozen=True)
class Resumen:
    """Medidas de una serie. `modas` está vacía si todos los valores se repiten igual.

    Los cuartiles se calculan con el método lineal, el de las hojas de cálculo. La desviación
    muestral no existe con un solo dato.
    """

    n: int
    media: float
    mediana: float
    modas: tuple[float, ...]
    minimo: float
    maximo: float
    desviacion_poblacional: float
    desviacion_muestral: float | None
    cuartil_1: float
    cuartil_3: float

    @property
    def rango(self) -> float:
        """Diferencia entre el máximo y el mínimo."""
        return self.maximo - self.minimo


@dataclass(frozen=True)
class Frecuencia:
    """Veces que sale una categoría y su parte del total, de 0 a 1."""

    categoria: str
    absoluta: int
    relativa: float


@dataclass(frozen=True)
class Intervalos:
    """Intervalos cerrados por la izquierda; el último, también por la derecha."""

    bordes: tuple[float, ...]
    cuentas: tuple[int, ...]


def resumir(valores: Sequence[float]) -> Resumen:
    """Lanza `ErrorEstadistica` si no hay valores."""
    if not valores:
        raise ErrorEstadistica(M_("No hay valores que resumir"))
    q1, mediana, q3 = np.quantile(valores, (0.25, 0.5, 0.75), method="linear")
    return Resumen(
        len(valores), float(np.mean(valores)), float(mediana), _modas(valores), min(valores),
        max(valores), float(np.std(valores)),
        float(np.std(valores, ddof=1)) if len(valores) > 1 else None, float(q1), float(q3))


def _modas(valores: Sequence[float]) -> tuple[float, ...]:
    veces = Counter(valores)
    mayor = max(veces.values())
    modas = tuple(sorted(v for v, n in veces.items() if n == mayor))
    return () if len(modas) == len(veces) > 1 else modas


def frecuencias(categorias: Sequence[str]) -> tuple[Frecuencia, ...]:
    """Una por categoría distinta, en el orden en que aparecen."""
    return tuple(
        Frecuencia(c, n, n / len(categorias)) for c, n in Counter(categorias).items())


def contar_categorias(datos: Datos) -> Datos:
    """Datos con cada categoría una vez y su frecuencia absoluta como única serie."""
    tabla = frecuencias(datos.categorias)
    return Datos(
        tuple(f.categoria for f in tabla), (Serie("", tuple(float(f.absoluta) for f in tabla)),),
        datos.nombre_categorias)


def agrupar_en_intervalos(
    valores: Sequence[float], cantidad: int | None = None, ancho: float | None = None
) -> Intervalos:
    """Con el número o el ancho de intervalos elegido o, si no, por la regla de Sturges.

    Con `ancho`, los bordes son múltiplos suyos. Lanza `ErrorEstadistica`.
    """
    if cantidad is not None and ancho is not None:
        raise ErrorEstadistica(M_("Elija el número de intervalos o su ancho, no los dos"))
    menor, mayor = min(valores), max(valores)
    if ancho is not None:
        if not (math.isfinite(ancho) and ancho > 0):
            raise ErrorEstadistica(M_("El ancho de los intervalos debe ser mayor que 0"))
        inicio = math.floor(menor / ancho + 1e-9) * ancho
        cantidad = max(math.ceil((mayor - inicio) / ancho - 1e-9), 1)
    else:
        if cantidad is None:
            # Techo de log2(n), más 1; si todos son iguales, un intervalo a su alrededor.
            cantidad = (len(valores) - 1).bit_length() + 1 if menor < mayor else 1
        if menor == mayor:
            menor, mayor = menor - 0.5, mayor + 0.5
        inicio = menor
        ancho = (mayor - menor) / max(cantidad, 1)
    if not 1 <= cantidad <= MAX_INTERVALOS:
        raise ErrorEstadistica(M_(
            "Debe haber entre 1 y {maximo} intervalos, no {cantidad}",
            maximo=MAX_INTERVALOS, cantidad=cantidad))
    # Sin los restos de la suma de decimales, que moverían un dato de intervalo.
    bordes = [float(f"{inicio + i * ancho:.15g}") for i in range(cantidad + 1)]
    bordes[0], bordes[-1] = min(bordes[0], menor), max(bordes[-1], mayor)
    cuentas, _ = np.histogram(valores, bins=bordes)
    return Intervalos(tuple(bordes), tuple(int(c) for c in cuentas))
