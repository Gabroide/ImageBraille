"""Base de datos local del aula: conexión, esquema y migraciones. Nunca sale del equipo."""

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.configuracion import ruta_configuracion

# Órdenes que llevan de cada versión a la siguiente; la primera parte de una base vacía.
# Privacidad: no se añade ningún campo del alumnado que no esté en `docs/REFERENCIA_8.md`.
MIGRACIONES: tuple[tuple[str, ...], ...] = (
    (
        """CREATE TABLE grupos (
            id INTEGER PRIMARY KEY,
            nombre TEXT NOT NULL,
            curso TEXT NOT NULL,
            asignatura TEXT NOT NULL,
            archivado INTEGER NOT NULL)""",
        """CREATE TABLE alumnos (
            id INTEGER PRIMARY KEY,
            grupo_id INTEGER NOT NULL REFERENCES grupos(id),
            nombre_o_alias TEXT NOT NULL,
            tabla_braille TEXT NOT NULL,
            perfil_lector TEXT NOT NULL,
            notas TEXT NOT NULL)""",
        """CREATE TABLE registro (
            id INTEGER PRIMARY KEY,
            fecha_iso TEXT NOT NULL,
            docente TEXT NOT NULL,
            alumno_id INTEGER REFERENCES alumnos(id),
            grupo_id INTEGER REFERENCES grupos(id),
            titulo TEXT NOT NULL,
            ruta TEXT NOT NULL,
            huella_sha256 TEXT NOT NULL,
            impresora TEXT NOT NULL,
            modelo TEXT NOT NULL,
            hojas INTEGER NOT NULL,
            caras INTEGER NOT NULL,
            copias INTEGER NOT NULL,
            puntos INTEGER NOT NULL,
            legibilidad INTEGER,
            copia_ruta TEXT)""",
    ),
)
VERSION = len(MIGRACIONES)


class ErrorAula(ValueError):
    """La base de datos no se puede usar o un dato no es válido; el mensaje es para el usuario."""


def ruta_base() -> Path:
    """Archivo de la base de datos, junto a la configuración del usuario."""
    return ruta_configuracion().with_name("aula.sqlite")


def carpeta_copias() -> Path:
    """Carpeta de las copias exactas de lo impreso."""
    return ruta_configuracion().with_name("registro")


def borrar_copias(copias: Iterable[str]) -> None:
    """Borra las copias exactas, solo dentro de su carpeta, diga lo que diga la ruta guardada."""
    for copia in copias:
        (carpeta_copias() / Path(copia).name).unlink(missing_ok=True)


@contextmanager
def conectar(ruta: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Base de datos con el esquema al día, que se cierra al salir. La crea si falta.

    Lanza `ErrorAula` si algo falla en la base, también dentro del bloque, y `OSError` si no se
    puede crear su carpeta.
    """
    ruta = ruta or ruta_base()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    base = None
    try:
        base = sqlite3.connect(ruta, isolation_level=None)  # las transacciones, a mano
        base.row_factory = sqlite3.Row
        base.execute("PRAGMA foreign_keys=ON")
        base.execute("PRAGMA secure_delete=ON")  # lo borrado no queda en el archivo
        _migrar(base)
        yield base
    except sqlite3.Error as error:
        raise ErrorAula(M_(
            "No se puede usar la base de datos del alumnado ({ruta}): {error}. "
            "Cierre las demás ventanas de ImaBraille e inténtelo de nuevo.",
            ruta=ruta, error=error)) from error
    finally:
        if base is not None:
            base.close()


@contextmanager
def transaccion(base: sqlite3.Connection) -> Iterator[None]:
    """Guarda todos los cambios del bloque o, si hay un error, ninguno."""
    base.execute("BEGIN IMMEDIATE")
    try:
        yield
        base.execute("COMMIT")
    except BaseException:
        if base.in_transaction:
            base.execute("ROLLBACK")
        raise


def _version(base: sqlite3.Connection) -> int:
    return base.execute("PRAGMA user_version").fetchone()[0]


def _migrar(base: sqlite3.Connection) -> None:
    version = _version(base)
    if version == VERSION:
        return
    if version > VERSION:
        raise ErrorAula(M_(
            "Los datos del alumnado son de una versión más reciente de ImaBraille. "
            "Actualice el programa."))
    with transaccion(base):
        # Otra ventana del programa puede haberla puesto al día mientras se esperaba.
        for ordenes in MIGRACIONES[_version(base):]:
            for orden in ordenes:
                base.execute(orden)
        base.execute(f"PRAGMA user_version={VERSION}")
