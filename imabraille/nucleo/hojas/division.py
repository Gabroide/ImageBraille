"""Reparto de un gráfico en una cuadrícula de hojas.

El gráfico se dibuja y se edita una sola vez en la malla de una `PaginaGrande`, como en cualquier
otra página. Después se corta, así que los cortes no cambian el dibujo.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from math import ceil

from imabraille.i18n import M_, Mensaje
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.legibilidad.origen import Clase, Elemento, Punto
from imabraille.nucleo.legibilidad.reglas import Zona
from imabraille.nucleo.pagina import HOLGURA_MALLA, Pagina

MAX_HOJAS = 3  # en cada dirección
SOLAPE_MAX_MM = 15.0
# Puntos que se puede mover un corte para no atravesar claves, símbolos ni rótulos.
DESPLAZAMIENTO_MAX = 4
# Puntos nuevos que debe aportar como mínimo cada hoja que se añade.
_AVANCE_MIN = 16


class ErrorHojas(ValueError):
    """El gráfico no se puede repartir como se pide."""


@dataclass(frozen=True)
class Cuadricula:
    """Filas y columnas de hojas."""

    filas: int
    columnas: int

    def __post_init__(self) -> None:
        if not (1 <= self.filas <= MAX_HOJAS and 1 <= self.columnas <= MAX_HOJAS):
            raise ErrorHojas(M_(
                "Harían falta {filas} filas y {columnas} columnas de hojas, y el máximo es de "
                "{maximo} × {maximo}. Elija una escala menor o un papel más grande.",
                filas=self.filas, columnas=self.columnas, maximo=MAX_HOJAS))

    @property
    def hojas(self) -> int:
        return self.filas * self.columnas


@dataclass(frozen=True)
class PaginaGrande(Pagina):
    """Página imaginaria con todo el gráfico, que se imprime en varias hojas iguales a `hoja`.

    No está sujeta a los límites del papel. Las páginas de texto que se hagan para ella tienen el
    tamaño de la hoja.
    """

    hoja: Pagina = field(kw_only=True)
    solape_mm: float = field(default=10.0, kw_only=True)

    def __post_init__(self) -> None:
        super().__post_init__()
        _comprobar_solape(self.solape_mm)

    def _comprobar_papel(self) -> None:
        """No es un papel de verdad."""

    @classmethod
    def para_hojas(
        cls, hoja: Pagina, cuadricula: Cuadricula, solape_mm: float = 10.0
    ) -> "PaginaGrande":
        """La mayor que cabe en esas hojas."""
        solape = _en_puntos(solape_mm, hoja)
        filas = hoja.filas + (cuadricula.filas - 1) * _avance(hoja.filas, solape)
        columnas = hoja.columnas + (cuadricula.columnas - 1) * _avance(hoja.columnas, solape)
        return cls._con_malla(hoja, filas // 4 * 4, columnas // 2 * 2, solape_mm)

    @classmethod
    def para_tamano(
        cls, hoja: Pagina, ancho_mm: float, alto_mm: float, solape_mm: float = 10.0
    ) -> "PaginaGrande":
        """La justa para un gráfico de ese tamaño. Lanza `ErrorHojas` si necesita demasiadas hojas."""
        filas, columnas = (
            ceil(round(largo / hoja.distancia_mm, 6)) + 1 for largo in (alto_mm, ancho_mm))
        pagina = cls._con_malla(hoja, ceil(filas / 4) * 4, ceil(columnas / 2) * 2, solape_mm)
        _ = pagina.cuadricula  # comprueba que no pasa del máximo
        return pagina

    @classmethod
    def _con_malla(
        cls, hoja: Pagina, filas: int, columnas: int, solape_mm: float
    ) -> "PaginaGrande":
        izquierdo, derecho = hoja.margen_izquierdo_mm, hoja.margen_derecho_mm
        superior, inferior = hoja.margen_superior_mm, hoja.margen_inferior_mm
        holgura = HOLGURA_MALLA / 100
        return cls(
            izquierdo + derecho + holgura + columnas * hoja.distancia_mm,
            superior + inferior + holgura + filas * hoja.distancia_mm,
            hoja.distancia_mm, izquierdo, derecho, superior, inferior, hoja.modelo,
            hoja=hoja, solape_mm=solape_mm)

    @property
    def caracteres_por_linea(self) -> int:
        return self.hoja.caracteres_por_linea

    @property
    def lineas_por_pagina(self) -> int:
        return self.hoja.lineas_por_pagina

    @property
    def solape(self) -> int:
        """Filas o columnas de puntos que se repiten en dos hojas vecinas."""
        return _en_puntos(self.solape_mm, self.hoja)

    @property
    def cuadricula(self) -> Cuadricula:
        """Hojas que hacen falta. Lanza `ErrorHojas` si son demasiadas."""
        return Cuadricula(
            _cuantas(self.filas, self.hoja.filas, self.solape),
            _cuantas(self.columnas, self.hoja.columnas, self.solape))


@dataclass(frozen=True)
class Hoja:
    """Una de las hojas: su número desde 1, su lugar en la cuadrícula desde 0 y su parte de la malla."""

    numero: int
    fila: int
    columna: int
    zona: Zona


@dataclass(frozen=True)
class Division:
    """Hojas en orden de lectura. Cada corte es la fila o la columna donde empieza otra hoja."""

    cuadricula: Cuadricula
    cortes_filas: tuple[int, ...]
    cortes_columnas: tuple[int, ...]
    solape: int
    hojas: tuple[Hoja, ...]
    avisos: tuple[Mensaje, ...] = ()

    def hoja(self, fila: int, columna: int) -> Hoja | None:
        """La que ocupa ese lugar de la cuadrícula, o None si está fuera."""
        if 0 <= fila < self.cuadricula.filas and 0 <= columna < self.cuadricula.columnas:
            return self.hojas[fila * self.cuadricula.columnas + columna]
        return None


def zonas_indivisibles(grafica: PaginaGrafica) -> list[Zona]:
    """Lo que un corte no debe atravesar: claves con su guía, símbolos y rótulos dibujados."""
    grupos: dict[Elemento, list[Punto]] = {}
    for punto, elementos in grafica.origen.vigente(grafica.malla).puntos.items():
        for elemento in elementos:
            if elemento.clase in (Clase.CLAVE, Clase.SIMBOLO):
                grupos.setdefault(elemento, []).append(punto)
    zonas = []
    for puntos in grupos.values():
        filas, columnas = zip(*puntos)
        zonas.append(Zona(min(filas), min(columnas), max(filas), max(columnas)))
    if grafica.encaje is not None:
        paso = grafica.malla.pagina.distancia_mm
        for rotulo in grafica.rotulos:
            if rotulo.como_lineas:
                r = rotulo.rectangulo
                x0, y0 = grafica.encaje.a_mm(r.x, r.y)
                x1, y1 = grafica.encaje.a_mm(r.x + r.ancho, r.y + r.alto)
                zonas.append(Zona(*(round(mm / paso) for mm in (y0, x0, y1, x1))))
    return zonas


def dividir(pagina: PaginaGrande, zonas: Iterable[Zona] = ()) -> Division:
    """Coloca los cortes, moviéndolos si atraviesan alguna de las zonas, y numera las hojas."""
    zonas, cuadricula, solape = list(zonas), pagina.cuadricula, pagina.solape
    filas, mal_filas = _ajustar(
        _cortes_ideales(pagina.filas, cuadricula.filas, solape), solape,
        [(z.fila0, z.fila1) for z in zonas])
    columnas, mal_columnas = _ajustar(
        _cortes_ideales(pagina.columnas, cuadricula.columnas, solape), solape,
        [(z.columna0, z.columna1) for z in zonas])
    avisos = [
        M_("El corte entre las filas de hojas {una} y {otra} atraviesa alguna clave, símbolo o "
           "rótulo.", una=n + 1, otra=n + 2) for n in mal_filas]
    avisos += [
        M_("El corte entre las columnas de hojas {una} y {otra} atraviesa alguna clave, símbolo o "
           "rótulo.", una=n + 1, otra=n + 2) for n in mal_columnas]
    lugares = (
        (fila, columna, vertical, horizontal)
        for fila, vertical in enumerate(_partes(filas, pagina.filas, solape))
        for columna, horizontal in enumerate(_partes(columnas, pagina.columnas, solape)))
    hojas = tuple(
        Hoja(numero, fila, columna, Zona(f0, c0, f1, c1))
        for numero, (fila, columna, (f0, f1), (c0, c1)) in enumerate(lugares, 1))
    return Division(cuadricula, filas, columnas, solape, hojas, tuple(avisos))


# Cuentas de una dirección, en puntos.
def _comprobar_solape(solape_mm: float) -> None:
    if not 0 <= solape_mm <= SOLAPE_MAX_MM:
        raise ErrorHojas(M_(
            "El solapamiento debe estar entre 0 y {maximo:.0f} mm.", maximo=SOLAPE_MAX_MM))


def _en_puntos(mm: float, hoja: Pagina) -> int:
    return int(mm / hoja.distancia_mm + 0.5)


def _avance(capacidad: int, solape: int) -> int:
    """Lo que añade otra hoja: se descuentan la franja repetida y el sitio para mover los cortes."""
    avance = capacidad - solape - 2 * DESPLAZAMIENTO_MAX
    if avance < _AVANCE_MIN:
        raise ErrorHojas(M_(
            "La hoja es demasiado pequeña para repartir el gráfico. Elija un papel más grande, "
            "menos margen o menos solapamiento."))
    return avance


def _cuantas(total: int, capacidad: int, solape: int) -> int:
    return 1 if total <= capacidad else 1 + ceil((total - capacidad) / _avance(capacidad, solape))


def _cortes_ideales(total: int, hojas: int, solape: int) -> list[int]:
    """Reparto igualado. Las hojas centrales son menores porque sus dos cortes se pueden mover."""
    if hojas == 1:
        return []
    lado = ceil((total + (hojas - 1) * solape + (hojas - 2) * DESPLAZAMIENTO_MAX) / hojas)
    return [
        lado - solape + n * (lado - DESPLAZAMIENTO_MAX - solape) for n in range(hojas - 1)]


def _ajustar(
    ideales: Sequence[int], solape: int, tramos: Sequence[tuple[int, int]]
) -> tuple[tuple[int, ...], list[int]]:
    """Cortes que atraviesan menos tramos, lo más cerca posible del ideal, y cuáles atraviesan alguno.

    Cada corte son dos líneas: donde empieza una hoja y donde acaba la anterior.
    """
    def atravesados(corte: int) -> int:
        return sum(
            any(inicio < linea <= fin for linea in {corte, corte + solape})
            for inicio, fin in tramos)

    cortes = tuple(
        min(range(ideal - DESPLAZAMIENTO_MAX, ideal + DESPLAZAMIENTO_MAX + 1),
            key=lambda corte: (atravesados(corte), abs(corte - ideal)))
        for ideal in ideales)
    return cortes, [n for n, corte in enumerate(cortes) if atravesados(corte)]


def _partes(cortes: Sequence[int], total: int, solape: int) -> list[tuple[int, int]]:
    """Primer y último punto de cada hoja."""
    return list(zip((0, *cortes), (*(c + solape - 1 for c in cortes), total - 1)))
