"""Índice local de una biblioteca. SQLite no va en la carpeta compartida: ahí se dañaría."""

import hashlib
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.aula.base_datos import transaccion
from imabraille.nucleo.comparacion import sin_tildes
from imabraille.nucleo.configuracion import ruta_configuracion
from imabraille.nucleo.errores import anotar

from .almacen import Almacen
from .entrada import Entrada, ErrorBiblioteca, escribir_entrada, leer_entrada

_VERSION = 1  # si cambia, el índice se hace de nuevo
_ESQUEMA = (
    """CREATE TABLE entradas (
        id TEXT PRIMARY KEY, marca INTEGER NOT NULL, anterior TEXT, contenido BLOB)""",
    "CREATE VIRTUAL TABLE textos USING fts5(id UNINDEXED, titulo, descripcion, tema, etiquetas)",
    # La última versión de cada trabajo.
    """CREATE VIEW ultimas AS SELECT id, contenido FROM entradas
        WHERE contenido IS NOT NULL AND id NOT IN (
            SELECT anterior FROM entradas WHERE anterior IS NOT NULL)""",
)
_LIMPIEZA = (
    "DROP VIEW IF EXISTS ultimas", "DROP TABLE IF EXISTS entradas", "DROP TABLE IF EXISTS textos")


@dataclass(frozen=True)
class Cambios:
    """Lo que ha cambiado en la carpeta. `danadas` son todas las que no se pueden leer."""

    nuevas: int
    quitadas: int
    danadas: tuple[str, ...]


def ruta_indice(carpeta: Path) -> Path:
    """Archivo del índice de esa biblioteca, junto a la configuración del usuario."""
    ruta = os.path.normcase(os.path.abspath(carpeta))
    huella = hashlib.sha256(ruta.encode("utf-8")).hexdigest()[:16]
    return ruta_configuracion().with_name(f"biblioteca_{huella}.sqlite")


class Indice:
    """Copia de los metadatos para buscar. Se puede borrar: se hace de nuevo con `actualizar`."""

    def __init__(self, almacen: Almacen) -> None:
        self._almacen = almacen
        self._ruta = ruta_indice(almacen.carpeta)

    @contextmanager
    def _conectar(self) -> Iterator[sqlite3.Connection]:
        base = None
        try:
            self._ruta.parent.mkdir(parents=True, exist_ok=True)
            base = sqlite3.connect(self._ruta, isolation_level=None)
            with transaccion(base):
                self._preparar(base)
            yield base
        except (sqlite3.Error, OSError) as error:
            raise ErrorBiblioteca(M_(
                "No se puede usar el índice de la biblioteca ({ruta}): {error}. Cierre las demás "
                "ventanas de ImaBraille e inténtelo de nuevo.",
                ruta=self._ruta, error=error)) from error
        finally:
            if base is not None:
                base.close()

    @staticmethod
    def _preparar(base: sqlite3.Connection) -> None:
        """Crea las tablas si faltan o son de otra versión."""
        if base.execute("PRAGMA user_version").fetchone()[0] == _VERSION:
            return
        for orden in _LIMPIEZA + _ESQUEMA:
            base.execute(orden)
        base.execute(f"PRAGMA user_version={_VERSION}")

    def reconstruir(self) -> Cambios:
        """Hace el índice de nuevo, también si el archivo está dañado."""
        try:
            self._ruta.unlink(missing_ok=True)
        except OSError as error:
            raise ErrorBiblioteca(M_(
                "No se puede usar el índice de la biblioteca ({ruta}): {error}. Cierre las demás "
                "ventanas de ImaBraille e inténtelo de nuevo.",
                ruta=self._ruta, error=error)) from error
        return self._actualizar()

    def actualizar(self) -> Cambios:
        """Lee solo las entradas que han cambiado. Si el índice falta o está dañado, todas."""
        try:
            return self._actualizar()
        except ErrorBiblioteca as error:
            # Las demás clases de error de SQLite, como que esté ocupado, no son por daños.
            if type(error.__cause__) is not sqlite3.DatabaseError:
                raise
            anotar(f"Índice de la biblioteca dañado: {self._ruta}", error)
            return self.reconstruir()

    def _actualizar(self) -> Cambios:
        # La carpeta se lee antes de tocar el índice: si la red falla, queda como estaba.
        marcas = {id_: self._almacen.marca(id_) for id_ in self._almacen.ids()}
        presentes = {id_: marca for id_, marca in marcas.items() if marca is not None}
        with self._conectar() as base:
            conocidas = dict(base.execute("SELECT id, marca FROM entradas"))
        cambiadas = {
            id_: self._leer(id_) for id_, marca in presentes.items()
            if conocidas.get(id_) != marca}
        quitadas = conocidas.keys() - presentes.keys()
        with self._conectar() as base:
            with transaccion(base):
                for id_ in quitadas | cambiadas.keys():
                    base.execute("DELETE FROM entradas WHERE id=?", (id_,))
                    base.execute("DELETE FROM textos WHERE id=?", (id_,))
                for id_, entrada in cambiadas.items():
                    self._anadir(base, id_, presentes[id_], entrada)
            danadas = tuple(f[0] for f in base.execute(
                "SELECT id FROM entradas WHERE contenido IS NULL ORDER BY id"))
        nuevas = sum(entrada is not None for entrada in cambiadas.values())
        return Cambios(nuevas, len(quitadas), danadas)

    def _leer(self, id_: str) -> Entrada | None:
        """None si está dañada: no impide usar las demás."""
        try:
            return self._almacen.leer(id_)
        except ErrorBiblioteca as error:
            anotar(f"Entrada de la biblioteca que no se puede leer: {id_}", error)
            return None

    @staticmethod
    def _anadir(
        base: sqlite3.Connection, id_: str, marca: int, entrada: Entrada | None
    ) -> None:
        if entrada is None:
            base.execute("INSERT INTO entradas VALUES (?, ?, NULL, NULL)", (id_, marca))
            return
        base.execute("INSERT INTO entradas VALUES (?, ?, ?, ?)", (
            id_, marca, entrada.anterior, escribir_entrada(entrada)))
        datos = entrada.datos
        textos = (datos.titulo, datos.descripcion, datos.tema, " ".join(datos.etiquetas))
        base.execute(
            "INSERT INTO textos VALUES (?, ?, ?, ?, ?)", (id_, *map(sin_tildes, textos)))

    def ultimas(self, consulta: str | None = None) -> list[Entrada]:
        """La última versión de cada entrada; con una `consulta` de FTS5, por relevancia.

        No lee la carpeta de la biblioteca.
        """
        with self._conectar() as base:
            if consulta is None:
                filas = base.execute("SELECT id, contenido FROM ultimas")
            else:  # los pesos son los de las columnas de `textos`
                filas = base.execute(
                    """SELECT ultimas.id, contenido FROM textos
                        JOIN ultimas ON ultimas.id = textos.id WHERE textos MATCH ?
                        ORDER BY bm25(textos, 0, 10, 1, 4, 4), ultimas.id""", (consulta,))
            return [leer_entrada(contenido, id_) for id_, contenido in filas]
