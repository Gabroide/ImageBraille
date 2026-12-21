"""Catálogos de traducción: extraer las cadenas, actualizar los `.po`, compilarlos y comprobarlos.

Uso: `python -m herramientas.traducciones extraer|actualizar|compilar|comprobar`.
"""

import argparse
import sys
from pathlib import Path
from string import Formatter

from babel.messages.catalog import Catalog, Message
from babel.messages.extract import DEFAULT_KEYWORDS, extract_from_dir
from babel.messages.mofile import write_mo
from babel.messages.pofile import read_po, write_po

from imabraille import __version__
from imabraille.i18n import CARPETA, DOMINIO, IDIOMAS, ORIGINAL

CODIGO = Path(__file__).resolve().parents[1] / "imabraille"
IDIOMAS_TRADUCIDOS = [idioma for idioma in IDIOMAS if idioma != ORIGINAL]
# Además de `_`, `N_`, `ngettext` y `pgettext`, los métodos de `Contenido` y los mensajes del núcleo.
_CABECERA = "# Traducción de ImaBraille."
_FUNCIONES = {**DEFAULT_KEYWORDS, "t": None, "nt": (1, 2), "M_": None, "MN_": (1, 2)}


def ruta_plantilla(carpeta: Path) -> Path:
    """Archivo con todas las cadenas sin traducir."""
    return carpeta / f"{DOMINIO}.pot"


def ruta_po(carpeta: Path, idioma: str) -> Path:
    """Catálogo que se edita. El compilado está al lado, con la extensión `.mo`."""
    return carpeta / idioma / "LC_MESSAGES" / f"{DOMINIO}.po"


def extraer(carpeta: Path = CARPETA) -> int:
    """Escribe la plantilla con las cadenas marcadas en el código y devuelve cuántas hay."""
    plantilla = Catalog(
        project="ImaBraille", version=__version__, header_comment=_CABECERA)
    for archivo, linea, mensaje, comentarios, contexto in extract_from_dir(
        CODIGO, keywords=_FUNCIONES, comment_tags=("Traducción:",), strip_comment_tags=True
    ):
        lugar = f"{CODIGO.name}/{Path(archivo).as_posix()}"
        plantilla.add(
            mensaje, locations=[(lugar, linea)], auto_comments=comentarios, context=contexto)
    carpeta.mkdir(parents=True, exist_ok=True)
    _escribir(plantilla, ruta_plantilla(carpeta))
    return len(plantilla)


def actualizar(carpeta: Path = CARPETA) -> None:
    """Pasa las cadenas de la plantilla a cada `.po`, sin perder lo traducido."""
    plantilla = leer(ruta_plantilla(carpeta))
    for idioma in IDIOMAS_TRADUCIDOS:
        ruta = ruta_po(carpeta, idioma)
        catalogo = leer(ruta, idioma) if ruta.exists() else Catalog(
            idioma, project="ImaBraille", version=__version__, header_comment=_CABECERA,
            fuzzy=False)
        catalogo.update(plantilla, no_fuzzy_matching=True)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        _escribir(catalogo, ruta)


def compilar(carpeta: Path = CARPETA) -> None:
    """Crea el `.mo` de cada `.po`. Las cadenas vacías o dudosas quedan en castellano."""
    for idioma in IDIOMAS_TRADUCIDOS:
        ruta = ruta_po(carpeta, idioma)
        with ruta.with_suffix(".mo").open("wb") as archivo:
            write_mo(archivo, leer(ruta, idioma))


def comprobar(carpeta: Path = CARPETA) -> list[str]:
    """Errores de las traducciones: marcadores que faltan, sobran o están mal escritos."""
    errores = []
    for idioma in IDIOMAS_TRADUCIDOS:
        for mensaje in leer(ruta_po(carpeta, idioma), idioma):
            if mensaje.id:
                errores += [f"{idioma}: {error}" for error in _errores(mensaje)]
    return errores


def resumen(carpeta: Path = CARPETA) -> list[str]:
    """Cuántas cadenas hay traducidas en cada idioma."""
    lineas = []
    for idioma in IDIOMAS_TRADUCIDOS:
        mensajes = [m for m in leer(ruta_po(carpeta, idioma), idioma) if m.id]
        hechas = sum(all(_formas(m.string)) and not m.fuzzy for m in mensajes)
        lineas.append(f"{idioma}: {hechas} de {len(mensajes)} cadenas traducidas.")
    return lineas


def leer(ruta: Path, idioma: str | None = None) -> Catalog:
    """Catálogo de un `.po` o de la plantilla."""
    with ruta.open("rb") as archivo:
        return read_po(archivo, idioma, DOMINIO)


def _escribir(catalogo: Catalog, ruta: Path) -> None:
    # Sin números de línea, para que el archivo no cambie con cada retoque del código.
    with ruta.open("wb") as archivo:
        write_po(archivo, catalogo, width=100, sort_by_file=True, include_lineno=False)


def _formas(texto: str | tuple[str, ...] | list[str]) -> tuple[str, ...]:
    return (texto,) if isinstance(texto, str) else tuple(texto)


def _marcadores(texto: str) -> set[str]:
    return {nombre for _, nombre, _, _ in Formatter().parse(texto) if nombre is not None}


def _errores(mensaje: Message) -> list[str]:
    originales = _formas(mensaje.id)
    # El singular puede no llevar la cantidad: cada forma debe coincidir con alguna original.
    validos = [_marcadores(original) for original in originales]
    errores = []
    for traduccion in filter(None, _formas(mensaje.string)):
        try:
            marcadores = _marcadores(traduccion)
        except ValueError:
            errores.append(f"llaves mal cerradas en «{traduccion}».")
            continue
        if marcadores not in validos:
            distintos = ", ".join(f"{{{m}}}" for m in sorted(marcadores ^ validos[-1]))
            errores.append(f"faltan o sobran {distintos} en «{traduccion}» («{originales[0]}»).")
    return errores


def main(argumentos: list[str] | None = None) -> int:
    """Ejecuta una orden. Devuelve 1 si `comprobar` encuentra errores."""
    analizador = argparse.ArgumentParser(description="Catálogos de traducción de ImaBraille.")
    analizador.add_argument("orden", choices=("extraer", "actualizar", "compilar", "comprobar"))
    orden = analizador.parse_args(argumentos).orden
    if orden == "extraer":
        print(f"{extraer()} cadenas en {ruta_plantilla(CARPETA)}.")
    elif orden == "actualizar":
        actualizar()
        print("\n".join(resumen()))
    elif orden == "compilar":
        compilar()
        print(f"Catálogos compilados: {', '.join(IDIOMAS_TRADUCIDOS)}.")
    else:
        errores = comprobar()
        print("\n".join([*resumen(), *errores]))
        return 1 if errores else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
