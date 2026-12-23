"""Carpeta de la biblioteca, local o compartida por varios docentes.

Cada entrada es una subcarpeta con su UUID por nombre. Se escribe aparte y se le cambia el nombre al
terminar, y después no cambia: nadie ve una entrada a medias ni pisa la de otro.
"""

import os
import shutil
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.fichas.modelo import MaterialIncrustado
from imabraille.nucleo.proyecto import EXTENSION

from .contenido import Contenido, dibujar_miniatura, escribir, leer, paginas_de, papel_de, tipo_de
from .entrada import (
    DatosEntrada, Entrada, ErrorBiblioteca, TipoEntrada, es_id, escribir_entrada, leer_entrada,
)

ENTRADA_JSON = "entrada.json"
MINIATURA = "miniatura.png"
TRABAJO = {
    TipoEntrada.PROYECTO: "proyecto.imabraille", TipoEntrada.FICHA: "ficha.imaficha"}
DIAS_PAPELERA = 30
_PAPELERA = "_papelera"
_TEMPORAL = ".tmp"
_FECHA = "%Y%m%dT%H%M%S"
_HORAS_TEMPORAL = 24  # lo que se deja a medio escribir por un corte se borra después
# Windows no admite rutas de 260 caracteres; dentro de la carpeta hacen falta estos.
MAX_RUTA = 259 - len(f"/{_PAPELERA}/20260101T000000_{uuid.UUID(int=0)}/proyecto.imabraille")
_INTENTOS, _ESPERA_S = 5, 0.1


def _renombrar(origen: Path, destino: Path) -> None:
    """Insiste un poco: el antivirus u otro equipo pueden tener abierto un archivo de la carpeta."""
    for intento in range(1, _INTENTOS + 1):
        try:
            origen.rename(destino)
            return
        except FileExistsError:
            raise
        except PermissionError:
            if intento == _INTENTOS:
                raise
            time.sleep(_ESPERA_S)


class Almacen:
    """Entradas de una carpeta que ya existe. Lanza `ErrorBiblioteca` si no se puede leer."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = Path(os.path.abspath(carpeta))
        if len(str(self.carpeta)) > MAX_RUTA:
            raise ErrorBiblioteca(M_(
                "La ruta de la biblioteca es demasiado larga: tiene {largo} caracteres y caben "
                "{maximo}. Elija una carpeta con una ruta más corta.",
                largo=len(str(self.carpeta)), maximo=MAX_RUTA))
        self.ids()
        self.solo_lectura = not self._se_puede_escribir()

    def _se_puede_escribir(self) -> bool:
        prueba = self.carpeta / f"{uuid.uuid4()}{_TEMPORAL}"
        try:
            prueba.mkdir()
            prueba.rmdir()
        except OSError:
            return False
        return True

    def exigir_escritura(self) -> None:
        """Lanza `ErrorBiblioteca` si la biblioteca es de solo lectura."""
        if self.solo_lectura:
            raise ErrorBiblioteca(M_(
                "La biblioteca «{ruta}» es de solo lectura: puede buscar y abrir trabajos, pero no "
                "guardar ni borrar. Pida permiso de escritura a quien administra la carpeta.",
                ruta=self.carpeta))

    def _error(self, error: OSError) -> ErrorBiblioteca:
        return ErrorBiblioteca(M_(
            "No se puede usar la biblioteca «{ruta}». {causa}",
            ruta=self.carpeta, causa=explicar_archivo(error)))

    # Lectura.
    def ids(self) -> set[str]:
        """Identificadores de todas las entradas, también de las versiones anteriores."""
        try:
            return {nombre for nombre in os.listdir(self.carpeta) if es_id(nombre)}
        except OSError as error:
            raise self._error(error) from error

    def marca(self, id_: str) -> int | None:
        """Fecha de modificación de los metadatos, o None si la entrada ya no está."""
        try:
            return (self.carpeta / id_ / ENTRADA_JSON).stat().st_mtime_ns
        except FileNotFoundError:
            return None
        except OSError as error:
            raise self._error(error) from error

    def leer(self, id_: str) -> Entrada:
        """Metadatos de una entrada."""
        return leer_entrada(self._archivo(id_, ENTRADA_JSON), id_)

    def leer_trabajo(self, entrada: Entrada) -> bytes:
        """Archivo del proyecto o de la ficha."""
        return self._archivo(entrada.id, TRABAJO[entrada.tipo])

    def material(self, entrada: Entrada) -> MaterialIncrustado:
        """Una copia del proyecto, para un ejercicio."""
        if entrada.tipo is TipoEntrada.FICHA:
            raise ErrorBiblioteca(M_(
                "«{titulo}» es una ficha y no puede ser el material de un ejercicio. "
                "Ábrala con «Abrir copia» y cámbiela.", titulo=entrada.datos.titulo))
        return MaterialIncrustado(f"{entrada.datos.titulo}{EXTENSION}", self.leer_trabajo(entrada))

    def leer_miniatura(self, entrada: Entrada) -> bytes:
        """Imagen PNG."""
        return self._archivo(entrada.id, MINIATURA)

    def abrir(self, entrada: Entrada) -> Contenido:
        """Una copia del trabajo: cambiarla no cambia la entrada."""
        try:
            return leer(entrada.tipo, self.leer_trabajo(entrada), entrada.datos.titulo)
        except ErrorBiblioteca:
            raise
        except ValueError as error:
            raise ErrorBiblioteca(*error.args) from error

    def _archivo(self, id_: str, nombre: str) -> bytes:
        if not es_id(id_):
            raise ErrorBiblioteca(M_("El identificador de la entrada no es válido."))
        try:
            return (self.carpeta / id_ / nombre).read_bytes()
        except FileNotFoundError as error:
            raise ErrorBiblioteca(M_(
                "La entrada ya no está en la biblioteca o le falta «{nombre}». "
                "Puede que otra persona la haya borrado.", nombre=nombre)) from error
        except OSError as error:
            raise self._error(error) from error

    # Escritura.
    def crear(self, datos: DatosEntrada, contenido: Contenido) -> Entrada:
        """Guarda un trabajo nuevo. De una ficha se guarda la plantilla."""
        return self._guardar(datos, contenido, 1, None)

    def versionar(self, anterior: Entrada, datos: DatosEntrada, contenido: Contenido) -> Entrada:
        """Guarda una versión nueva; la anterior queda como estaba.

        Si dos docentes cambian la misma a la vez, quedan las dos versiones.
        """
        return self._guardar(datos, contenido, anterior.version + 1, anterior.id)

    def _guardar(
        self, datos: DatosEntrada, contenido: Contenido, version: int, anterior: str | None
    ) -> Entrada:
        self.exigir_escritura()
        fecha = datetime.now().astimezone().isoformat(timespec="microseconds")
        entrada = Entrada(
            str(uuid.uuid4()), tipo_de(contenido), datos, fecha, version, anterior)
        try:
            trabajo = escribir(contenido)
            miniatura = dibujar_miniatura(
                paginas_de(contenido, datos.tabla), papel_de(contenido))
        except (ErrorTraduccion, ValueError) as error:
            raise ErrorBiblioteca(M_(
                "No se puede guardar «{titulo}» en la biblioteca. {causa}",
                titulo=datos.titulo, causa=error)) from error
        self.incorporar(entrada, trabajo, miniatura)
        return entrada

    def incorporar(self, entrada: Entrada, trabajo: bytes, miniatura: bytes) -> bool:
        """Escribe una entrada ya hecha. Devuelve False, sin tocar nada, si su `id` ya está."""
        self.exigir_escritura()
        destino = self.carpeta / entrada.id
        # Con una parte al azar: dos equipos pueden importar el mismo paquete a la vez.
        temporal = self.carpeta / f"{entrada.id}.{uuid.uuid4().hex[:8]}{_TEMPORAL}"
        archivos = {
            TRABAJO[entrada.tipo]: trabajo, MINIATURA: miniatura,
            ENTRADA_JSON: escribir_entrada(entrada)}
        try:
            if destino.exists():
                return False
            temporal.mkdir()
            for nombre, datos in archivos.items():
                with (temporal / nombre).open("xb") as archivo:
                    archivo.write(datos)
                    archivo.flush()
                    os.fsync(archivo.fileno())
            _renombrar(temporal, destino)
        except FileExistsError:
            return False
        except OSError as error:
            raise self._error(error) from error
        finally:
            shutil.rmtree(temporal, ignore_errors=True)
        return True

    # Papelera.
    def borrar(self, entrada: Entrada, ahora: datetime | None = None) -> None:
        """Mueve a la papelera la entrada y sus versiones anteriores, para que no reaparezcan.

        Se quedan las anteriores que también lo son de otra versión.
        """
        self.exigir_escritura()
        cuando = (ahora or datetime.now()).strftime(_FECHA)
        papelera = self.carpeta / _PAPELERA
        try:
            papelera.mkdir(exist_ok=True)
            for id_ in reversed(self._cadena(entrada)):  # si se corta, sigue a la vista la última
                try:
                    _renombrar(self.carpeta / id_, papelera / f"{cuando}_{id_}")
                except FileNotFoundError:  # la ha borrado otra persona
                    continue
        except OSError as error:
            raise self._error(error) from error

    def _cadena(self, entrada: Entrada) -> list[str]:
        """La entrada y las anteriores que solo son suyas."""
        siguientes: dict[str, set[str]] = {}
        anteriores: dict[str, str | None] = {}
        for id_ in self.ids():
            try:
                anteriores[id_] = self.leer(id_).anterior
            except ErrorBiblioteca:  # dañada
                continue
            siguientes.setdefault(anteriores[id_] or "", set()).add(id_)
        cadena, anterior = [entrada.id], entrada.anterior
        while anterior in anteriores and anterior not in cadena and (
            siguientes[anterior] <= set(cadena)):
            cadena.append(anterior)
            anterior = anteriores[anterior]
        return cadena

    def vaciar_papelera(self, ahora: datetime | None = None) -> int:
        """Elimina del todo lo borrado hace 30 días o más, y los restos de escrituras cortadas.

        Devuelve cuántas entradas ha eliminado. En una biblioteca de solo lectura no hace nada.
        """
        if self.solo_lectura:
            return 0
        ahora, eliminadas = ahora or datetime.now(), 0
        try:
            papelera = self.carpeta / _PAPELERA
            for carpeta in list(papelera.iterdir()) if papelera.exists() else []:
                fecha, _, id_ = carpeta.name.partition("_")
                try:
                    borrada = datetime.strptime(fecha, _FECHA)
                except ValueError:  # no es de la biblioteca
                    continue
                if es_id(id_) and ahora - borrada >= timedelta(days=DIAS_PAPELERA):
                    shutil.rmtree(carpeta, ignore_errors=True)
                    eliminadas += not carpeta.exists()
            limite = (ahora - timedelta(hours=_HORAS_TEMPORAL)).timestamp()
            for resto in self.carpeta.glob(f"*{_TEMPORAL}"):
                if es_id(resto.name[:36]) and resto.stat().st_mtime < limite:
                    shutil.rmtree(resto, ignore_errors=True)
        except FileNotFoundError:  # otra persona la está vaciando
            return eliminadas
        except OSError as error:
            raise self._error(error) from error
        return eliminadas
