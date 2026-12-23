"""Lo común a los lotes: hacer los archivos uno tras otro, con avance, cancelación y errores."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import count
from pathlib import Path
from time import perf_counter

from imabraille.i18n import M_, unir

from .braille.traductor import ErrorTraduccion
from .cancelacion import Cancelado, Comprobar, comprobar_bandera
from .errores import anotar, explicar_archivo
from .informe_lote import Avance, InformeLote, ResultadoArchivo


def recorrer(
    origenes: Sequence[Path], convertir: Callable[[Path, Comprobar], ResultadoArchivo],
    avisar: Callable[[Avance], None], cancelado: Callable[[], bool],
) -> InformeLote:
    """Llama a `convertir` con cada origen. Si uno falla, sigue con el resto.

    `avisar` recibe dos avances por archivo, al empezar y al terminar. Cuando `cancelado` vale
    True se deja el archivo en curso.
    """
    inicio, comprobar = perf_counter(), comprobar_bandera(cancelado)
    resultados: list[ResultadoArchivo] = []
    total = len(origenes)
    for numero, origen in enumerate(origenes, 1):
        avisar(Avance(numero, total, origen))
        try:
            resultado = _convertir(origen, convertir, comprobar)
        except Cancelado:
            break
        resultados.append(resultado)
        avisar(Avance(numero, total, origen, resultado))
    return InformeLote(
        tuple(resultados), tuple(origenes[len(resultados):]), perf_counter() - inicio)


def _convertir(
    origen: Path, convertir: Callable[[Path, Comprobar], ResultadoArchivo], comprobar: Comprobar
) -> ResultadoArchivo:
    """Los errores quedan en el resultado. Lanza `Cancelado`."""
    inicio = perf_counter()
    try:
        comprobar()
        return replace(convertir(origen, comprobar), segundos=perf_counter() - inicio)
    except Cancelado:
        raise
    except OSError as error:
        mensaje = explicar_archivo(error)
    except (ErrorTraduccion, ValueError) as error:
        mensaje = str(error)
    except Exception as error:  # noqa: BLE001 - un archivo no debe parar los demás
        anotar(f"Error no previsto al convertir «{origen}»", error)
        mensaje = M_("Error inesperado. Los detalles están en el registro del programa.")
    # El informe ya da la ruta; en los anuncios, entera sería muy larga de oír.
    mensaje = unir((mensaje,)).sustituir(str(origen), origen.name)
    return ResultadoArchivo(origen, perf_counter() - inicio, error=mensaje)


def guardar_nuevo(carpeta: Path, nombre: str, extension: str, datos: bytes) -> Path:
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
