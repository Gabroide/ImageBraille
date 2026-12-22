"""Tipos de los elementos de una figura."""

from enum import Enum


class TipoLinea(Enum):
    """Qué parte de la recta que pasa por dos puntos se dibuja."""

    SEGMENTO = "segmento"
    RECTA = "recta"
    SEMIRRECTA = "semirrecta"
    VECTOR = "vector"  # segmento con flecha al final


class TipoPoligono(Enum):
    """Nombre del polígono. El valor es también la clave de su texto."""

    POLIGONO = "poligono"
    REGULAR = "regular"
    TRIANGULO = "triangulo"
    RECTANGULO = "rectangulo"
    CUADRADO = "cuadrado"
    ROMBO = "rombo"
    PARALELOGRAMO = "paralelogramo"
    TRAPECIO = "trapecio"


CON_CENTRO = frozenset({
    TipoPoligono.REGULAR, TipoPoligono.RECTANGULO, TipoPoligono.CUADRADO, TipoPoligono.ROMBO,
    TipoPoligono.PARALELOGRAMO})


class TipoCircular(Enum):
    """El círculo y el sector se pueden rellenar; la circunferencia y el arco son solo líneas."""

    CIRCUNFERENCIA = "circunferencia"
    CIRCULO = "circulo"
    ARCO = "arco"
    SECTOR = "sector"


class TipoConica(Enum):
    """Las cónicas que no se cierran."""

    PARABOLA = "parabola"
    HIPERBOLA = "hiperbola"
