"""Conversión por lotes: varios archivos, uno tras otro, con las mismas opciones."""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import count
from pathlib import Path
from time import perf_counter

from imabraille.i18n import CASTELLANO, MN_, M_, Contenido, unir
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.microcapsulado import OpcionesMicrocapsulado, generar_microcapsulado
from imabraille.impresion.tinta_pdf import OpcionesTinta, avisos_tinta
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.cancelacion import Cancelado, Comprobar, comprobar_bandera
from imabraille.nucleo.conversion_documento import ConversorDocumento, EstadoDocumento
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.errores import anotar, explicar_archivo
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.imagen import EXTENSIONES_IMAGEN, codificar_png
from imabraille.nucleo.importacion.geogebra import EXTENSION_GEOGEBRA, importar_geogebra
from imabraille.nucleo.importacion.geogebra_paginas import paginas_de
from imabraille.nucleo.importacion.modelo import EXTENSIONES_VECTORIALES
from imabraille.nucleo.informe_lote import Avance, InformeLote, ResultadoArchivo
from imabraille.nucleo.lectura.carga import EXTENSIONES, cargar
from imabraille.nucleo.legibilidad.perfiles import PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.legibilidad.resumen import resumir
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda

ADMITIDAS = (*EXTENSIONES_IMAGEN, *EXTENSIONES_VECTORIALES, EXTENSION_GEOGEBRA, *EXTENSIONES)
NOMBRE_INFORME = "informe_lote"
# Los informes de otros lotes son `.txt`, pero no son documentos que convertir.
_ES_INFORME = re.compile(rf"{NOMBRE_INFORME}( \(\d+\))?\.txt", re.IGNORECASE)
_TEMPORAL_OFFICE = "~$"  # lo crea Word mientras tiene abierto un documento


class ErrorLote(ValueError):
    """El lote no puede empezar; el mensaje es para el usuario."""


@dataclass(frozen=True)
class OpcionesLote:
    """Opciones comunes a todos los archivos."""

    pagina: Pagina
    preajuste: str
    tabla: Tabla = Tabla.ESPANOL
    formato: Formato = Formato.IBE
    impactos: int = 1
    tinta: AjustesTinta = AjustesTinta()
    perfil: str = PERFIL_PREDETERMINADO  # de lector, para la revisión de legibilidad
    microcapsulado: AjustesMicrocapsulado = AjustesMicrocapsulado()


@dataclass(frozen=True)
class Lote:
    """Imágenes y documentos que se convierten y carpeta donde se guardan."""

    archivos: tuple[Path, ...]
    opciones: OpcionesLote
    salida: Path


def buscar_archivos(carpeta: Path, subcarpetas: bool = False) -> tuple[Path, ...]:
    """Imágenes y documentos de la carpeta, por orden alfabético. Lanza `ErrorLote`."""
    if not carpeta.is_dir():
        raise ErrorLote(M_("No existe la carpeta «{carpeta}». Compruebe la ruta.", carpeta=carpeta))
    try:
        encontrados = [
            ruta for ruta in (carpeta.rglob("*") if subcarpetas else carpeta.iterdir())
            if ruta.suffix.lower() in ADMITIDAS and ruta.is_file()
            and not ruta.name.startswith(_TEMPORAL_OFFICE) and not _ES_INFORME.fullmatch(ruta.name)]
    except OSError as error:
        raise ErrorLote(M_(
            "No se puede leer «{ruta}». {causa}", ruta=carpeta, causa=explicar_archivo(error),
        )) from error
    return tuple(sorted(encontrados, key=lambda ruta: str(ruta).casefold()))


def ejecutar(
    lote: Lote, avisar: Callable[[Avance], None], cancelado: Callable[[], bool],
    idioma: Contenido = CASTELLANO,
) -> InformeLote:
    """Convierte los archivos y guarda el informe, en `idioma`. Si uno falla, sigue con el resto.

    `avisar` recibe dos avances por archivo, al empezar y al terminar. Cuando `cancelado` vale
    True se deja el archivo en curso. Lanza `ErrorLote` si no se puede empezar.
    """
    if not lote.archivos:
        raise ErrorLote(M_("No hay imágenes ni documentos que convertir."))
    try:
        lote.salida.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ErrorLote(M_(
            "No se puede usar la carpeta de salida «{ruta}». {causa}",
            ruta=lote.salida, causa=explicar_archivo(error))) from error
    inicio, comprobar = perf_counter(), comprobar_bandera(cancelado)
    resultados: list[ResultadoArchivo] = []
    total = len(lote.archivos)
    for numero, origen in enumerate(lote.archivos, 1):
        avisar(Avance(numero, total, origen))
        try:
            resultado = _convertir_archivo(origen, lote, comprobar)
        except Cancelado:
            break
        resultados.append(resultado)
        avisar(Avance(numero, total, origen, resultado))
    informe = InformeLote(
        tuple(resultados), lote.archivos[len(resultados):], perf_counter() - inicio)
    try:
        ruta = _guardar(
            lote.salida, NOMBRE_INFORME, ".txt", informe.texto().en(idioma).encode("utf-8"))
    except OSError as error:
        return replace(informe, error_informe=explicar_archivo(error))
    return replace(informe, ruta=ruta)


def _convertir_archivo(origen: Path, lote: Lote, comprobar: Comprobar) -> ResultadoArchivo:
    """Convierte y guarda un archivo; los errores quedan en el resultado. Lanza `Cancelado`."""
    inicio, opciones = perf_counter(), lote.opciones
    try:
        comprobar()
        extension = origen.suffix.lower()
        convertir = _documento if extension in EXTENSIONES else _imagen
        if extension == EXTENSION_GEOGEBRA:
            convertir = _geogebra
        paginas, avisos = convertir(origen, opciones, comprobar)
        datos, propios = _escribir(paginas, opciones)
        avisos += propios
        legibilidad = resumir(paginas, PERFILES[opciones.perfil])
        comprobar()
        salida = _guardar(lote.salida, origen.stem, opciones.formato.extension, datos)
    except Cancelado:
        raise
    except OSError as error:
        mensaje = explicar_archivo(error)
    except (ErrorTraduccion, ValueError) as error:
        mensaje = str(error)
    except Exception as error:  # noqa: BLE001 - un archivo no debe parar los demás
        anotar(f"Error no previsto al convertir «{origen}»", error)
        mensaje = M_("Error inesperado. Los detalles están en el registro del programa.")
    else:
        # Sin las imágenes originales: las de todo el lote ocuparían mucha memoria.
        paginas = tuple(
            replace(h, imagen=b"") if isinstance(h, PaginaGrafica) else h for h in paginas)
        return ResultadoArchivo(
            origen, perf_counter() - inicio, salida, paginas, avisos, legibilidad=legibilidad)
    # El informe ya da la ruta; en los anuncios, entera sería muy larga de oír.
    mensaje = unir((mensaje,)).sustituir(str(origen), origen.name)
    return ResultadoArchivo(origen, perf_counter() - inicio, error=mensaje)


def _escribir(
    paginas: tuple[PaginaBraille, ...], opciones: OpcionesLote
) -> tuple[bytes, tuple[str, ...]]:
    """Contenido del archivo y avisos propios de su formato."""
    pagina, formato = opciones.pagina, opciones.formato
    if formato is Formato.MICROCAPSULADO:
        return generar_microcapsulado(paginas, OpcionesMicrocapsulado(
            pagina, tabla=opciones.tabla, ajustes=opciones.microcapsulado))
    datos = exportar(paginas, pagina, formato, opciones.impactos, opciones.tinta)
    if formato is Formato.PDF:
        return datos, avisos_tinta(paginas, OpcionesTinta(pagina, opciones.tinta))
    return datos, ()


def _imagen(
    origen: Path, opciones: OpcionesLote, comprobar: Comprobar
) -> tuple[tuple[PaginaBraille, ...], tuple[str, ...]]:
    preajuste = PREAJUSTES[opciones.preajuste]
    proceso = Proceso.desde_archivo(origen, opciones.pagina, comprobar)
    resultado = proceso.ejecutar(preajuste.preproceso, preajuste.filtro)
    avisos = []
    if proceso.importacion is not None:
        avisos += [*proceso.importacion.avisos, *resultado.avisos_claves]
    if not resultado.malla.contar():
        avisos.append(
            M_("No tiene ningún punto y su página saldrá en blanco. Pruebe otro preajuste."))
    if resultado.conversion.avisos:
        avisos.append(MN_(
            "Tiene líneas demasiado juntas en {n} sitio.",
            "Tiene líneas demasiado juntas en {n} sitios.", len(resultado.conversion.avisos)))
    original = b""
    if opciones.formato is Formato.PDF:
        original = (
            origen.read_bytes() if proceso.importacion is None else codificar_png(proceso.imagen))
    # Una imagen no lleva rótulos en los lotes; los textos de un dibujo sí, y piden su leyenda.
    paginas = paginas_con_leyenda(
        resultado.malla, proceso.rotulos, f"Leyenda de {origen.stem}", opciones.tabla,
        imagen=original, origen=resultado.origen)
    return tuple(paginas), tuple(avisos)


def _geogebra(
    origen: Path, opciones: OpcionesLote, comprobar: Comprobar
) -> tuple[tuple[PaginaBraille, ...], tuple[str, ...]]:
    importacion = importar_geogebra(origen)
    comprobar()
    return paginas_de(importacion, opciones.pagina, opciones.tabla)


def _documento(
    origen: Path, opciones: OpcionesLote, comprobar: Comprobar
) -> tuple[tuple[PaginaBraille, ...], tuple[str, ...]]:
    documento = cargar(origen)
    estado = replace(
        EstadoDocumento.inicial(documento, origen.name, opciones.pagina), tabla=opciones.tabla,
    ).con_preajuste(opciones.preajuste)
    resultado = ConversorDocumento(documento, comprobar).convertir(estado)
    if not resultado.paginas:
        raise ValueError(unir((M_("No tiene nada que convertir."), *resultado.avisos)))
    return resultado.paginas, resultado.avisos


def _guardar(carpeta: Path, nombre: str, extension: str, datos: bytes) -> Path:
    """Escribe un archivo nuevo. Si el nombre existe, añade « (2)», « (3)»… (OSError)."""
    for numero in count(1):
        ruta = carpeta / f"{nombre}{f' ({numero})' if numero > 1 else ''}{extension}"
        try:
            archivo = ruta.open("xb")
        except FileExistsError:
            continue
        try:
            with archivo:
                archivo.write(datos)
        except OSError:
            ruta.unlink(missing_ok=True)
            raise
        return ruta
