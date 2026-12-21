"""Datos tal como los escribe el usuario: texto, importación de archivos y resumen leído."""

import csv
import io
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from imabraille.i18n import MN_, M_, N_, unir
from imabraille.nucleo.braille.tratamiento import decodificar_texto
from imabraille.nucleo.funciones.definicion import ErrorDatos

from .datos import EXTENSIONES_TEXTO, Datos, ErrorEstadistica, leer_archivo, leer_texto

TEXTO = "texto"  # campo de los errores de los datos


class PrimeraLinea(Enum):
    """Qué contiene la primera línea, con su nombre para el usuario."""

    AUTOMATICA = N_("decidir automáticamente")
    TITULOS = N_("es de títulos")
    DATO = N_("es un dato")


@dataclass(frozen=True)
class DatosEscritos:
    """El texto de los datos, sin comprobar, y cómo se lee su primera línea."""

    texto: str = ""
    primera: PrimeraLinea = PrimeraLinea.AUTOMATICA

    def leer(self) -> Datos:
        """Lanza `ErrorDatos`, con el lugar del error, si el texto no vale."""
        cabecera = {PrimeraLinea.TITULOS: True, PrimeraLinea.DATO: False}.get(self.primera)
        try:
            return leer_texto(self.texto, cabecera)
        except ErrorEstadistica as error:
            raise ErrorDatos({TEXTO: unir((error, "."), "")}) from error


def importar(ruta: Path, hoja: str | None = None) -> DatosEscritos:
    """El contenido de un CSV, sin comprobar, o los datos de una hoja de un XLSX.

    Lanza `ErrorEstadistica` si el libro o sus datos no valen y `OSError` si no se puede abrir.
    """
    if ruta.suffix.lower() in EXTENSIONES_TEXTO:
        return DatosEscritos(decodificar_texto(ruta.read_bytes()))
    return _escribir(leer_archivo(ruta, hoja))


def describir_datos(datos: Datos) -> str:
    """Por ejemplo, «12 datos, 2 series: Chicos, Chicas»."""
    cantidad = len(datos.categorias or datos.series[0].valores)
    if not datos.series:
        return MN_(
            "{n} dato de texto, {distintos} distintos", "{n} datos de texto, {distintos} distintos",
            cantidad, distintos=len(set(datos.categorias)))
    total = MN_("{n} dato", "{n} datos", cantidad)
    if len(datos.series) == 1:
        nombre = datos.series[0].nombre
        if not nombre:
            return M_("{datos}, 1 serie", datos=total)
        return M_("{datos}, 1 serie: {nombre}", datos=total, nombre=nombre)
    nombres = [s.nombre or M_("serie {n}", n=i) for i, s in enumerate(datos.series, 1)]
    return M_(
        "{datos}, {cuantas} series: {nombres}", datos=total, cuantas=len(nombres),
        nombres=unir(nombres, ", "))


def _escribir(datos: Datos) -> DatosEscritos:
    """Los datos como texto que se vuelve a leer igual."""
    nombres = [datos.nombre_categorias, *(s.nombre for s in datos.series)]
    categorias: Sequence[str] = datos.categorias
    if datos.abscisas is not None:
        categorias = [_numero(x) for x in datos.abscisas]
    columnas = [[_numero(v) for v in s.valores] for s in datos.series]
    if categorias:
        columnas.insert(0, list(categorias))
    else:
        del nombres[0]
    filas = [list(f) for f in zip(*columnas)]
    primera = PrimeraLinea.DATO
    if any(nombres):
        filas.insert(0, nombres)
        primera = PrimeraLinea.TITULOS
    # Un salto de línea dentro de una celda partiría el dato en dos.
    filas = [[" ".join(c.split()) for c in fila] for fila in filas]
    if len(columnas) == 1:
        sencillo = DatosEscritos("\n".join(fila[0] for fila in filas), primera)
        if _se_lee_como(sencillo, datos):
            return sencillo
        # Con una primera columna vacía, que al leer no cuenta, el separador no es dudoso.
        filas = [["", *fila] for fila in filas]
    memoria = io.StringIO()
    csv.writer(memoria, delimiter=";", lineterminator="\n").writerows(filas)
    return DatosEscritos(memoria.getvalue(), primera)


def _se_lee_como(escritos: DatosEscritos, datos: Datos) -> bool:
    try:
        return escritos.leer() == datos
    except ErrorDatos:
        return False


def _numero(valor: float) -> str:
    """Con coma decimal y las 15 cifras que guarda una hoja de cálculo."""
    return f"{valor:.15g}".replace(".", ",")
