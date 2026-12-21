"""Carga de un documento con el lector que corresponde a su extensión."""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.errores import anotar, explicar_archivo
from imabraille.nucleo.lectura.modelo import BloqueDocumento, Documento, ErrorDocumento

EXTENSIONES = (".docx", ".odt", ".pdf", ".txt", ".html", ".htm")


def cargar(
    ruta: str | Path, reconocidas: Mapping[int, Sequence[BloqueDocumento]] | None = None
) -> Documento:
    """Lee el documento. Lanza `ErrorDocumento` con un mensaje para el usuario.

    `reconocidas`: bloques de las páginas escaneadas de un PDF, por número de página.
    """
    ruta = Path(ruta)
    leer = _lector(ruta)
    try:
        with ruta.open("rb"):
            pass  # Cada biblioteca explica a su manera que falta el archivo.
        documento = leer(ruta, reconocidas) if reconocidas else leer(ruta)
    except ErrorDocumento:
        raise
    except OSError as error:
        raise ErrorDocumento(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error
    except Exception as error:  # Un archivo dañado puede fallar de cualquier forma.
        anotar(f"Documento no legible: {ruta}", error)
        raise ErrorDocumento(M_(
            "No se puede abrir «{nombre}»: está dañado o su contenido no es {extension}. "
            "Ábralo en su programa y guárdelo de nuevo.",
            nombre=ruta.name, extension=ruta.suffix.lower())) from error
    if not documento.bloques and not documento.avisos:
        documento.avisos.append(M_("El documento no tiene texto ni imágenes."))
    return documento


def _lector(ruta: Path) -> Callable[..., Documento]:
    """Lector de la extensión. Se importa al usarlo para no retrasar el arranque."""
    match ruta.suffix.lower():
        case ".docx":
            from imabraille.nucleo.lectura.docx import leer
        case ".odt":
            from imabraille.nucleo.lectura.odt import leer
        case ".pdf":
            from imabraille.nucleo.lectura.pdf import leer
        case ".txt":
            from imabraille.nucleo.lectura.txt import leer
        case ".html" | ".htm":
            from imabraille.nucleo.lectura.html import leer
        case _:
            raise ErrorDocumento(M_(
                "«{nombre}» no es un documento admitido. Use {extensiones}; "
                "los .doc y .rtf se pueden guardar como .docx.",
                nombre=ruta.name, extensiones=", ".join(EXTENSIONES)))
    return leer
