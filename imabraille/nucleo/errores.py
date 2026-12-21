"""Explicaciones de errores para el usuario y registro de los detalles técnicos."""

import errno
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from imabraille.i18n import M_

# Al llegar a este tamaño el registro pasa a `registro.txt.1` y empieza otro.
TAMANO_MAX_REGISTRO = 500_000

_REGISTRO = logging.getLogger("imabraille")
_REGISTRO.propagate = False
_REGISTRO.addHandler(logging.NullHandler())


def explicar_archivo(error: OSError) -> str:
    """Frase con la causa de un error de archivo y qué puede hacer el usuario."""
    if isinstance(error, FileNotFoundError):
        return M_("El archivo o la carpeta no existe. Compruebe la ruta.")
    if isinstance(error, PermissionError):
        return M_(
            "Windows no da permiso. Cierre el archivo si está abierto en otro programa "
            "o elija otra carpeta.")
    if isinstance(error, IsADirectoryError):
        return M_("La ruta es una carpeta. Elija un archivo.")
    if error.errno == errno.ENOSPC:
        return M_("El disco está lleno. Libere espacio o elija otra unidad.")
    return M_(
        "{causa}. Compruebe que la unidad está conectada o elija otra carpeta.",
        causa=error.strerror or error)


def iniciar_registro(ruta: Path) -> None:
    """Dirige el registro al archivo dado. Si no se puede escribir, se sigue sin registro."""
    for anterior in list(_REGISTRO.handlers):
        _REGISTRO.removeHandler(anterior)
        anterior.close()
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        destino: logging.Handler = RotatingFileHandler(
            ruta, maxBytes=TAMANO_MAX_REGISTRO, backupCount=1, encoding="utf-8")
    except OSError:
        destino = logging.NullHandler()
    destino.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    _REGISTRO.addHandler(destino)


def anotar(texto: str, error: BaseException) -> None:
    """Escribe en el registro el texto y la traza completa del error."""
    _REGISTRO.error(texto, exc_info=(type(error), error, error.__traceback__))
