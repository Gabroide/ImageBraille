"""Las copias de una ficha para nadie, un alumno o un grupo: páginas, recuento y archivos."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

from imabraille.i18n import MN_, M_, N_, Mensaje, unir
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.microcapsulado import OpcionesMicrocapsulado, generar_microcapsulado
from imabraille.impresion.tinta_pdf import OpcionesTinta, avisos_tinta
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.aula.destinatario import Destinatario
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.braille.numeracion import numerar
from imabraille.nucleo.braille.tablas import contenido_de
from imabraille.nucleo.cancelacion import Comprobar
from imabraille.nucleo.caras import Reparto, repartir
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.informe_lote import Avance, InformeLote, ResultadoArchivo
from imabraille.nucleo.legibilidad.perfiles import PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.legibilidad.resumen import resumir
from imabraille.nucleo.recorrido_lote import guardar_nuevo, recorrer

from .composicion import TEXTOS, componer, componer_microcapsulado, tabla_de
from .modelo import ErrorFicha, Ficha, Version

MAX_NOMBRE = 60  # de cada parte del nombre de un archivo
_PROHIBIDOS = re.compile(r'[<>:"/\\|?*]')
_RESERVADOS = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)


class Versiones(Enum):
    """Qué copias se hacen de la ficha."""

    ALUMNO = N_("la del alumno")
    SOLUCIONARIO = N_("el solucionario")
    LAS_DOS = N_("las dos")

    @property
    def lista(self) -> tuple[Version, ...]:
        """Las versiones, en el orden en que se imprimen."""
        return tuple(Version) if self is Versiones.LAS_DOS else (Version[self.name],)


@dataclass(frozen=True)
class Copia:
    """Una versión de la ficha para un alumno, o para nadie. `nombre` es el de su archivo."""

    version: Version
    alumno: Alumno | None
    nombre: str


@dataclass(frozen=True)
class Preparacion:
    """Las copias ya compuestas, en el orden de sus resultados."""

    ficha: Ficha
    copias: tuple[Copia, ...]
    informe: InformeLote

    def documentos(self, con_numeros: bool = False) -> tuple[Sequence[PaginaBraille], ...]:
        """Páginas de cada copia sin errores. Numeradas pueden ser más."""
        pagina = self.ficha.pagina
        return tuple(
            numerar(paginas, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
            if con_numeros else paginas for paginas in self.informe.documentos)

    def procedencias(self, ruta: str) -> tuple[Procedencia, ...]:
        """De quién es cada uno de los `documentos`; `ruta` es la del archivo de la ficha."""
        return tuple(
            _procedencia(self.ficha, copia, hecha, ruta)
            for copia, hecha in zip(self.copias, self.informe.resultados) if hecha.paginas)

    def resumen(self, reparto: Reparto) -> Mensaje:
        """«24 fichas, 72 hojas.», con lo que ha fallado, y lo que ocupan."""
        hechas = [
            c.version for c, r in zip(self.copias, self.informe.resultados) if not r.error]
        fichas, soluciones = (hechas.count(v) for v in Version)
        cuantas = [
            *([MN_("{n} ficha", "{n} fichas", fichas)] if fichas or not soluciones else []),
            *([MN_("{n} solucionario", "{n} solucionarios", soluciones)] if soluciones else []),
            MN_("{n} hoja", "{n} hojas", len(reparto.hojas))]
        frases = [unir((unir(cuantas, ", "), "."), "")]
        if reparto.doble_cara:  # a una cara, las hojas ya dicen lo que ocupa
            frases.append(reparto.resumen())
        if self.informe.legibilidad is not None:
            frases.append(unir((self.informe.legibilidad.texto(), "."), ""))
        errores = self.informe.errores
        if errores:
            frases.append(M_("Con error, y no se harán: {n}.", n=len(errores)))
        renglones = [unir(frases)]
        renglones += [unir((r.origen.name, r.error), ": ") for r in errores]
        return unir((*renglones, *self.informe.avisos), "\n")


@dataclass(frozen=True)
class OpcionesFichas:
    """Cómo se guardan los archivos."""

    formato: Formato = Formato.IBE
    impactos: int = 1
    doble_cara: bool = False
    numerar: bool = False
    tinta: AjustesTinta = AjustesTinta()
    microcapsulado: AjustesMicrocapsulado = AjustesMicrocapsulado()
    ruta: str = ""  # del archivo de la ficha, para el registro de impresiones


def limpiar_nombre(texto: str) -> str:
    """El texto sin los caracteres que Windows no admite en el nombre de un archivo."""
    visible = "".join(c if c.isprintable() else " " for c in _PROHIBIDOS.sub(" ", texto))
    limpio = " ".join(visible.split())[:MAX_NOMBRE].strip(" .")
    return f"_{limpio}" if not limpio or _RESERVADOS.fullmatch(limpio) else limpio


def nombre_archivo(ficha: Ficha, version: Version, alumno: Alumno | None) -> str:
    """«Ana López - Funciones - Solucionario», sin extensión."""
    partes = [] if alumno is None else [limpiar_nombre(alumno.nombre)]
    partes.append(limpiar_nombre(ficha.cabecera.titulo))
    if version is Version.SOLUCIONARIO:
        partes.append(contenido_de(ficha.tabla).t(TEXTOS["solucionario"]))
    return " - ".join(partes)


def _procedencia(ficha: Ficha, copia: Copia, hecha: ResultadoArchivo, ruta: str) -> Procedencia:
    """Con el título de la ficha y no el del archivo, que lleva el nombre del alumno."""
    titulo = nombre_archivo(ficha, copia.version, None)
    return replace(hecha.procedencia, titulo=titulo, ruta=ruta, destinatario=copia.alumno)


def copias_de(
    ficha: Ficha, versiones: Versiones, destinatario: Destinatario | None,
    alumnos: Sequence[Alumno],
) -> tuple[Copia, ...]:
    """Las que hay que hacer: para un grupo, una por cada uno de los `alumnos` que son suyos.

    Primero van todas las de una versión y después las de la otra. Lanza `ErrorFicha`.
    """
    if not ficha.ejercicios:
        raise ErrorFicha(M_("La ficha no tiene ningún ejercicio. Añada uno."))
    quienes: Sequence[Alumno | None] = (destinatario,)
    if isinstance(destinatario, Grupo):
        quienes = [a for a in alumnos if a.grupo.id == destinatario.id]
        if not quienes:
            raise ErrorFicha(M_(
                "El grupo «{grupo}» no tiene alumnos. Añádalos en Aula, Alumnado.",
                grupo=destinatario.nombre))
    return tuple(
        Copia(version, alumno, nombre_archivo(ficha, version, alumno))
        for version in versiones.lista for alumno in quienes)


def preparar(
    ficha: Ficha, copias: Sequence[Copia], avisar: Callable[[Avance], None],
    cancelado: Callable[[], bool], perfil: str = PERFIL_PREDETERMINADO,
) -> Preparacion:
    """Compone las copias. Si una falla, sigue con las demás.

    `perfil` es el de las que no son de un alumno.
    """
    pendientes = iter(copias)

    def hacer(origen: Path, _comprobar: Comprobar) -> ResultadoArchivo:
        copia = next(pendientes)
        paginas = tuple(componer(ficha, copia.version, copia.alumno))
        lector = perfil if copia.alumno is None else copia.alumno.perfil
        legibilidad = resumir(paginas, PERFILES[lector])
        # Sin las imágenes originales, que solo hacen falta en la copia en tinta.
        ligeras = tuple(
            replace(h, imagen=b"") if isinstance(h, PaginaGrafica) else h for h in paginas)
        return ResultadoArchivo(
            origen, 0, paginas=ligeras, avisos=avisos_de(paginas), legibilidad=legibilidad)

    informe = recorrer([Path(c.nombre) for c in copias], hacer, avisar, cancelado)
    return Preparacion(ficha, tuple(copias), informe)


def avisos_de(paginas: Sequence[PaginaBraille]) -> tuple[Mensaje, ...]:
    """Lo que no ha cabido en los gráficos, como una clave."""
    return tuple(
        M_("Página {n}: {aviso}", n=n, aviso=pendiente.aviso)
        for n, hoja in enumerate(paginas, 1) if isinstance(hoja, PaginaGrafica)
        for pendiente in hoja.origen.pendientes)


def guardar(
    preparacion: Preparacion, carpeta: Path, opciones: OpcionesFichas,
    avisar: Callable[[Avance], None], cancelado: Callable[[], bool],
) -> InformeLote:
    """Guarda cada copia sin errores en su archivo. No deja informe: llevaría nombres de alumnos.

    Lanza `ErrorFicha` si no se puede usar la carpeta.
    """
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ErrorFicha(M_(
            "No se puede usar la carpeta de salida «{ruta}». {causa}",
            ruta=carpeta, causa=explicar_archivo(error))) from error
    correctas = [
        (copia, hecha) for copia, hecha in zip(preparacion.copias, preparacion.informe.resultados)
        if not hecha.error]
    pendientes = iter(correctas)

    def hacer(origen: Path, comprobar: Comprobar) -> ResultadoArchivo:
        copia, hecha = next(pendientes)
        datos, avisos = _escribir(preparacion.ficha, copia, hecha.paginas, opciones)
        comprobar()
        ruta = guardar_nuevo(carpeta, copia.nombre, opciones.formato.extension, datos)
        if opciones.formato is Formato.IBE:
            ficha = preparacion.ficha
            aviso = registrar(
                [datos], _procedencia(ficha, copia, hecha, opciones.ruta), ficha.pagina.modelo)
            avisos = avisos if aviso is None else (*avisos, aviso)
        return replace(hecha, origen=origen, salida=ruta, avisos=avisos)

    return recorrer([Path(c.nombre) for c, _ in correctas], hacer, avisar, cancelado)


def _escribir(
    ficha: Ficha, copia: Copia, paginas: Sequence[PaginaBraille], opciones: OpcionesFichas
) -> tuple[bytes, tuple[Mensaje, ...]]:
    """Contenido del archivo y avisos propios de su formato."""
    pagina, formato = ficha.pagina, opciones.formato
    if formato is Formato.MICROCAPSULADO:
        return generar_microcapsulado(
            componer_microcapsulado(ficha, copia.version, copia.alumno),
            OpcionesMicrocapsulado(
                pagina, tabla=tabla_de(ficha, copia.alumno), ajustes=opciones.microcapsulado))
    if formato is Formato.PDF:
        completas = componer(ficha, copia.version, copia.alumno)
        return (
            exportar(completas, pagina, formato, tinta=opciones.tinta),
            avisos_tinta(completas, OpcionesTinta(pagina, opciones.tinta)))
    if opciones.numerar:
        paginas = numerar(paginas, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
    reparto = repartir([paginas], opciones.doble_cara and formato is Formato.IBE)
    return exportar(
        reparto.caras, pagina, formato, opciones.impactos, doble_cara=reparto.doble_cara), ()
