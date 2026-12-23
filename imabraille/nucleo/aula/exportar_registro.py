"""El registro de impresiones como CSV o XLSX, con los nombres o anonimizado."""

import csv
import io
import re
from collections.abc import Iterable, Sequence
from pathlib import Path

from openpyxl import Workbook

from imabraille.i18n import CASTELLANO, Contenido, M_, N_
from imabraille.nucleo.comparacion import sin_tildes
from imabraille.nucleo.serializacion import escribir_seguro

from .registro import Anotacion

_RUTA = N_("Ruta")
_COLUMNAS = (
    N_("Fecha"), N_("Docente"), N_("Alumno"), N_("Grupo"), N_("Curso"), N_("Asignatura"),
    N_("Título"), _RUTA, N_("Impresora"), N_("Modelo"), N_("Hojas"), N_("Caras"), N_("Copias"),
    N_("Puntos"), N_("Legibilidad"), N_("Huella"))
_FORMULA = ("=", "+", "-", "@")  # con lo que una hoja de cálculo empieza una fórmula
_LARGO_APELLIDO = 4  # las palabras más cortas, salvo la primera, son «de», «del»…

Celda = str | int | None


def exportar_csv(
    anotaciones: Sequence[Anotacion], ruta: Path, nombres: Iterable[str] | None,
    idioma: Contenido = CASTELLANO,
) -> None:
    """Con `;` y BOM, para que Excel lo abra bien en castellano. `nombres`, como en `tabla`."""
    texto = io.StringIO(newline="")
    escritor = csv.writer(texto, delimiter=";")
    for fila in tabla(anotaciones, nombres, idioma):
        # Con el apóstrofo, Excel no toma un título como «=2x» por una fórmula.
        escritor.writerow([
            f"'{celda}" if isinstance(celda, str) and celda.startswith(_FORMULA) else celda
            for celda in fila])
    escribir_seguro(ruta, texto.getvalue().encode("utf-8-sig"))


def exportar_xlsx(
    anotaciones: Sequence[Anotacion], ruta: Path, nombres: Iterable[str] | None,
    idioma: Contenido = CASTELLANO,
) -> None:
    """Una sola hoja, con los títulos en la primera fila. `nombres`, como en `tabla`."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = M_("Registro").en(idioma)
    hoja.freeze_panes = "A2"
    for fila, celdas in enumerate(tabla(anotaciones, nombres, idioma), 1):
        for columna, valor in enumerate(celdas, 1):
            celda = hoja.cell(fila, columna, valor)
            if isinstance(valor, str):
                celda.data_type = "s"  # también lo que empieza por «=»
    datos = io.BytesIO()
    libro.save(datos)
    escribir_seguro(ruta, datos.getvalue())


def tabla(
    anotaciones: Sequence[Anotacion], nombres: Iterable[str] | None, idioma: Contenido = CASTELLANO
) -> list[list[Celda]]:
    """Títulos de las columnas y una fila por anotación.

    `nombres` son los de todo el alumnado, para anonimizar; con None salen los datos tal cual.
    Anonimizado, alumnos y docentes llevan un código, no hay rutas y se ocultan los títulos que
    pueden contener el nombre de un alumno.
    """
    anonimo = nombres is not None
    delatoras = _palabras_de(nombres) if anonimo else set()
    docentes = sorted({a.docente for a in anotaciones if a.docente})
    filas: list[list[Celda]] = [[idioma.t(titulo) for titulo in _COLUMNAS]]
    for a in anotaciones:
        docente, alumno, titulo = a.docente, a.alumno, a.titulo
        if anonimo:
            if docente:
                docente = M_("Docente {n}", n=docentes.index(docente) + 1).en(idioma)
            if a.alumno_id is not None:
                alumno = M_("Alumno {n}", n=a.alumno_id).en(idioma)
            if delatoras.intersection(_palabras(titulo)):
                titulo = M_("(título oculto)").en(idioma)
        grupo = ("", "", "") if a.grupo is None else (
            a.grupo.nombre, a.grupo.curso, a.grupo.asignatura)
        filas.append([
            f"{a.fecha:%Y-%m-%d %H:%M:%S}", docente, alumno, *grupo, titulo, a.ruta, a.impresora,
            a.modelo, a.hojas, a.caras, a.copias, a.puntos, a.legibilidad, a.huella])
    if anonimo:  # las rutas suelen llevar el usuario de Windows
        for fila in filas:
            del fila[_COLUMNAS.index(_RUTA)]
    return filas


def _palabras(texto: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", sin_tildes(texto))


def _palabras_de(nombres: Iterable[str]) -> set[str]:
    """Nombre de pila y apellidos de cada alumno."""
    return {
        palabra for nombre in nombres for n, palabra in enumerate(_palabras(nombre))
        if n == 0 or len(palabra) >= _LARGO_APELLIDO}
