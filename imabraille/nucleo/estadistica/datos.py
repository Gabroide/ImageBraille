"""Datos de un gráfico estadístico: lectura de texto pegado, CSV y XLSX."""

import csv
import datetime
import io
import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from imabraille.i18n import MN_, M_
from imabraille.nucleo.braille.tratamiento import decodificar_texto
from imabraille.nucleo.funciones.numeros import escribir_aproximado

MAX_SERIES = 3
EXTENSIONES_TEXTO = (".csv", ".tsv", ".txt")
EXTENSIONES_LIBRO = (".xlsx", ".xlsm")
# Por orden de preferencia: la coma puede ser decimal si hay otro separador.
_SEPARADORES = (";", "\t", ",")
_DECIMAL_SUELTO = re.compile(r"[+-]?\d+,\d+")
_NUMERO = re.compile(r"[+-]?(\d+|\d*[.,]\d+)([eE][+-]?\d+)?")
_MILES = re.compile(r"[+-]?[1-9]\d{0,2}(?:(\.)\d{3}(?:\.\d{3})*(,\d+)?|(,)\d{3}(?:,\d{3})*(\.\d+)?)")

Celda = str | float


class ErrorEstadistica(ValueError):
    """Datos que no se pueden leer. `linea` y `columna`, desde 1, dicen dónde, si se sabe."""

    def __init__(self, mensaje: str, linea: int | None = None, columna: int | None = None) -> None:
        super().__init__(mensaje)
        self.linea, self.columna = linea, columna


@dataclass(frozen=True)
class Serie:
    """Columna de valores. Sin nombre si los datos no tienen cabecera."""

    nombre: str
    valores: tuple[float, ...]


@dataclass(frozen=True)
class Datos:
    """Categorías y hasta 3 series de valores.

    Una lista de números es una serie sin categorías; una lista de textos, categorías sin
    series, que pueden repetirse. `abscisas` son las categorías como números, si lo son todas.
    """

    categorias: tuple[str, ...]
    series: tuple[Serie, ...]
    nombre_categorias: str = ""
    abscisas: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        largos = {len(s.valores) for s in self.series}
        largos |= {len(c) for c in (self.categorias, self.abscisas) if c}
        if len(largos) != 1 or 0 in largos:
            raise ErrorEstadistica(M_("No hay datos o las columnas no tienen los mismos"))
        if len(self.series) > MAX_SERIES:
            raise ErrorEstadistica(M_("Hay más de {n} columnas de valores", n=MAX_SERIES))
        if not all(math.isfinite(v) for s in self.series for v in s.valores):
            raise ErrorEstadistica(M_("Los valores deben ser números finitos"))


@dataclass(frozen=True)
class _Fila:
    linea: int
    celdas: list[Celda]


def leer_texto(texto: str, cabecera: bool | None = None) -> Datos:
    """Lee `categoría; valor`, una línea por dato, o un CSV con otro separador.

    Sin `cabecera` se deduce: la primera fila lo es si no tiene números y las demás sí.
    Lanza `ErrorEstadistica`.
    """
    separador = _separador(texto)
    if separador is None:
        filas = [_Fila(n, [linea.strip()]) for n, linea in enumerate(texto.splitlines(), 1)]
    else:
        filas = _filas_csv(texto, separador)
    decimal = "." if separador == "," else ","
    return _Lector(filas, decimal, lambda f, c, causa: M_(
        "En la línea {linea}, columna {columna}: {causa}", linea=f, columna=c, causa=causa,
    )).leer(cabecera)


def leer_archivo(ruta: Path, hoja: str | None = None, cabecera: bool | None = None) -> Datos:
    """Lee un CSV o un XLSX (la hoja indicada o la primera), según su extensión.

    Lanza `ErrorEstadistica` si el contenido no vale y `OSError` si no se puede abrir.
    """
    extension = ruta.suffix.lower()
    if extension in EXTENSIONES_TEXTO:
        return leer_texto(decodificar_texto(ruta.read_bytes()), cabecera)
    if extension not in EXTENSIONES_LIBRO:
        raise ErrorEstadistica(M_(
            "No se pueden leer datos de un archivo «{extension}». Use CSV o XLSX",
            extension=extension))
    libro = _abrir_libro(ruta)
    try:
        hojas = {h.title: h for h in libro.worksheets}
        if not hojas or hoja is not None and hoja not in hojas:
            raise ErrorEstadistica(
                M_("El libro no tiene la hoja «{n}»", n=hoja) if hoja else M_("El libro no tiene hojas"))
        elegida = hojas[hoja] if hoja is not None else next(iter(hojas.values()))
        filas = [
            _Fila(n, [_celda(v) for v in valores])
            for n, valores in enumerate(elegida.iter_rows(min_row=1, values_only=True), 1)]
    finally:
        libro.close()
    return _Lector(filas, ",", lambda f, c, causa: M_(
        "En la fila {fila}, columna {columna}: {causa}", fila=f, columna=get_column_letter(c),
        causa=causa)).leer(cabecera)


def hojas_de(ruta: Path) -> list[str]:
    """Nombres de las hojas de un XLSX. Lanza lo mismo que `leer_archivo`."""
    libro = _abrir_libro(ruta)
    try:
        return [h.title for h in libro.worksheets]
    finally:
        libro.close()


def _abrir_libro(ruta: Path):
    try:
        return load_workbook(ruta, read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, KeyError, ValueError) as error:
        raise ErrorEstadistica(M_("«{ruta}» no es un libro XLSX válido", ruta=ruta.name)) from error


def _celda(valor: object) -> Celda:
    if valor is None:
        return ""
    if isinstance(valor, datetime.datetime | datetime.date):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return float(valor)
    return str(valor).strip()


def _separador(texto: str) -> str | None:
    """El que está al menos en la mitad de las líneas. None si hay una sola columna."""
    lineas = [linea.strip(" ") for linea in texto.splitlines() if linea.strip()]
    for separador in _SEPARADORES:
        if lineas and 2 * sum(separador in linea for linea in lineas) >= len(lineas):
            # «3,5» en cada línea es una lista de decimales, aunque lleve un título sin coma.
            decimales = separador == "," and all(
                _DECIMAL_SUELTO.fullmatch(linea) for linea in lineas if "," in linea)
            return None if decimales else separador
    # Si está en menos líneas, a las demás les falta el valor. La coma puede ser del texto.
    return next((s for s in _SEPARADORES[:2] if s in texto), None)


def _filas_csv(texto: str, separador: str) -> list[_Fila]:
    lector = csv.reader(
        io.StringIO(texto, newline=""), delimiter=separador, skipinitialspace=True, strict=True)
    filas = []
    inicio = 1
    try:
        for celdas in lector:
            filas.append(_Fila(inicio, [c.strip() for c in celdas]))
            inicio = lector.line_num + 1
    except csv.Error as error:
        raise ErrorEstadistica(M_(
            "En la línea {linea}: hay unas comillas mal cerradas", linea=inicio), inicio) from error
    return filas


class _Lector:
    """Convierte las filas en `Datos` y dice dónde está cada error."""

    def __init__(
        self, filas: Sequence[_Fila], decimal: str, situar: Callable[[int, int, str], str]
    ) -> None:
        self._decimal, self._situar = decimal, situar
        llenas = [f for f in filas if any(c != "" for c in f.celdas)]
        if not llenas:
            raise ErrorEstadistica(M_("No hay datos"))
        # En una hoja, la tabla puede no empezar en la primera columna.
        self._primera = min(
            next(i for i, c in enumerate(f.celdas) if c != "") for f in llenas)
        self._filas = [_Fila(f.linea, _recortar(f.celdas[self._primera:])) for f in llenas]
        self._ancho = len(self._filas[0].celdas)

    def leer(self, cabecera: bool | None) -> Datos:
        if cabecera is None:
            cabecera = self._hay_cabecera()
        nombres = [""] * self._ancho
        if cabecera:
            nombres = [_escrita(c) for c in self._filas.pop(0).celdas]
        if not self._filas:
            raise ErrorEstadistica(M_("Solo hay una fila de títulos, sin datos"))
        if self._ancho > MAX_SERIES + 1:
            raise self._error(self._filas[0], MAX_SERIES + 1, M_(
                "hay más de {n} columnas de valores, además de las categorías", n=MAX_SERIES))
        for fila in self._filas:
            self._comprobar(fila)
        if self._ancho > 1:
            return self._con_categorias(nombres)
        if not any(_parece_numero(f.celdas[0]) for f in self._filas):
            return Datos(tuple(_escrita(f.celdas[0]) for f in self._filas), (), nombres[0])
        return Datos((), (Serie(nombres[0], self._valores(0)),))

    def _con_categorias(self, nombres: list[str]) -> Datos:
        series = tuple(Serie(nombres[i], self._valores(i)) for i in range(1, self._ancho))
        primeras = [f.celdas[0] for f in self._filas]
        abscisas = self._valores(0) if all(map(_parece_numero, primeras)) else None
        return Datos(tuple(map(_escrita, primeras)), series, nombres[0], abscisas)

    def _hay_cabecera(self) -> bool:
        """Si la primera fila no tiene números donde las demás tienen valores."""
        primera = self._filas[0].celdas
        if len(primera) > 1:
            # Sin nombre para las categorías, los números son títulos, como los años.
            return primera[0] == "" or not any(map(_parece_numero, primera[1:]))
        # En una lista de textos no se puede saber: se toman todos como datos.
        return not _parece_numero(primera[0]) and any(
            _parece_numero(f.celdas[0]) for f in self._filas[1:])

    def _comprobar(self, fila: _Fila) -> None:
        """Que tenga las columnas de la primera fila y ninguna celda vacía."""
        if len(fila.celdas) > self._ancho:
            raise self._error(fila, self._ancho, MN_(
                "sobra un valor. La primera fila tiene {n} columna",
                "sobra un valor. La primera fila tiene {n} columnas", self._ancho))
        for i in range(self._ancho):
            if i >= len(fila.celdas) or fila.celdas[i] == "":
                raise self._error(fila, i, M_("falta la categoría")
                                  if i == 0 and self._ancho > 1 else M_("falta el valor"))

    def _valores(self, columna: int) -> tuple[float, ...]:
        valores = []
        for fila in self._filas:
            try:
                valores.append(_numero(fila.celdas[columna], self._decimal))
            except ValueError as error:
                raise self._error(fila, columna, str(error)) from error
        return tuple(valores)

    def _error(self, fila: _Fila, indice: int, causa: str) -> ErrorEstadistica:
        columna = self._primera + indice + 1
        return ErrorEstadistica(self._situar(fila.linea, columna, causa), fila.linea, columna)


def _recortar(celdas: list[Celda]) -> list[Celda]:
    """Sin las celdas vacías del final."""
    while celdas and celdas[-1] == "":
        celdas = celdas[:-1]
    return celdas


def _escrita(celda: Celda) -> str:
    return celda if isinstance(celda, str) else escribir_aproximado(celda)


def _con_guion(texto: str) -> str:
    return texto.replace("\u2212", "-")  # signo menos tipográfico


def _parece_numero(celda: Celda) -> bool:
    if isinstance(celda, float):
        return True
    texto = _con_guion(celda)
    return bool(_NUMERO.fullmatch(texto) or _MILES.fullmatch(texto))


def _numero(celda: Celda, decimal: str) -> float:
    """El número, con `decimal` o, si no hay duda, con el otro signo como separador decimal."""
    if isinstance(celda, float):
        return celda
    texto = _con_guion(celda)
    if not _parece_numero(texto):
        raise ValueError(M_("«{celda}» no es un número", celda=celda))
    miles = _MILES.fullmatch(texto)
    if miles:
        signo = miles[1] or miles[3]
        if miles[2] or miles[4] or texto.count(signo) > 1:
            texto = texto.replace(signo, "")
        elif signo != decimal:
            sin_miles = texto.replace(signo, "")
            con_decimal = texto.replace(signo, decimal)
            raise ValueError(M_(
                "«{celda}» es dudoso: escriba {sin_miles} o {con_decimal}",
                celda=celda, sin_miles=sin_miles, con_decimal=con_decimal))
    valor = float(texto.replace(",", "."))
    if not math.isfinite(valor):
        raise ValueError(M_("«{celda}» es demasiado grande", celda=celda))
    return valor
