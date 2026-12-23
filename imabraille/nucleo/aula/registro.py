"""Registro de impresiones: anotar, consultar, sumar hojas, copias exactas y conservación."""

import getpass
import hashlib
import sqlite3
from calendar import monthrange
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.serializacion import escribir_seguro

from .alumnado import Alumno, Grupo
from .base_datos import ErrorAula, borrar_copias, carpeta_copias, transaccion
from .destinatario import Destinatario

ARCHIVO = "archivo"  # lo que se guarda como impresora de los `.prn` y los `.ibe`
_MES_INICIO_CURSO = 9
_CONSULTA = """SELECT registro.*, alumnos.nombre_o_alias, grupos.nombre, grupos.curso,
    grupos.asignatura, grupos.archivado
    FROM registro LEFT JOIN alumnos ON alumnos.id = registro.alumno_id
    LEFT JOIN grupos ON grupos.id = registro.grupo_id
    WHERE (:desde IS NULL OR fecha_iso >= :desde)
    AND (:siguiente IS NULL OR fecha_iso < :siguiente)
    AND (:alumno IS NULL OR registro.alumno_id = :alumno)
    AND (:grupo IS NULL OR registro.grupo_id = :grupo)
    AND (:asignatura IS NULL OR grupos.asignatura = :asignatura)
    AND (:impresora IS NULL OR impresora = :impresora)
    ORDER BY fecha_iso DESC, registro.id DESC"""


@dataclass(frozen=True)
class Procedencia:
    """De qué trabajo son unas páginas y para quién. `ruta` es la del proyecto, si tiene archivo.

    El título no debe llevar el nombre del alumno, que se guarda aparte.
    """

    titulo: str
    ruta: str = ""
    destinatario: Destinatario | None = None
    legibilidad: int | None = None  # puntuación

    @classmethod
    def de(
        cls, titulo: str, proyecto: Path | None, legibilidad: Legibilidad | None = None,
        destinatario: Destinatario | None = None,
    ) -> "Procedencia":
        """La de un trabajo con su archivo y la revisión de sus gráficos, si los tiene."""
        return cls(
            titulo, str(proyecto or ""), destinatario,
            None if legibilidad is None else legibilidad.puntuacion)


@dataclass(frozen=True)
class Entrega:
    """Lo que ha llegado a la impresora o al archivo. Hojas, caras y puntos son los de todas las copias."""

    procedencia: Procedencia
    datos: bytes
    impresora: str
    modelo: str
    hojas: int
    caras: int
    copias: int
    puntos: int


@dataclass(frozen=True)
class Anotacion:
    """Una fila del registro. `copia` es el nombre de su copia exacta, o None si no se guardó."""

    id: int
    fecha: datetime
    docente: str
    alumno_id: int | None
    alumno: str
    grupo: Grupo | None
    titulo: str
    ruta: str
    huella: str
    impresora: str
    modelo: str
    hojas: int
    caras: int
    copias: int
    puntos: int
    legibilidad: int | None
    copia: str | None


@dataclass(frozen=True)
class Filtros:
    """Lo que se busca; None no filtra. Los dos días entran."""

    desde: date | None = None
    hasta: date | None = None
    alumno_id: int | None = None
    grupo_id: int | None = None
    asignatura: str | None = None
    impresora: str | None = None


class Agrupacion(Enum):
    """Por qué se suman las hojas."""

    MES = "mes"
    GRUPO = "grupo"
    ASIGNATURA = "asignatura"


@dataclass(frozen=True)
class Total:
    """Suma de un mes («2026-03»), grupo o asignatura; `clave` vacía es sin grupo o sin asignatura."""

    clave: str
    entregas: int
    hojas: int


def anotar_entrega(
    base: sqlite3.Connection, entrega: Entrega, ahora: datetime, con_copia: bool = True
) -> int:
    """Añade la fila y, con `con_copia`, guarda los bytes si no están ya. Devuelve su `id`.

    Lanza `OSError` si no se puede guardar la copia; entonces no queda ninguna fila.
    """
    procedencia = entrega.procedencia
    para = procedencia.destinatario
    alumno_id, grupo = (para.id, para.grupo) if isinstance(para, Alumno) else (None, para)
    huella = hashlib.sha256(entrega.datos).hexdigest()
    copia = f"{huella}.ibe" if con_copia else None
    with transaccion(base):  # así nadie borra la copia compartida mientras se anota
        cursor = base.execute(
            "INSERT INTO registro (fecha_iso, docente, alumno_id, grupo_id, titulo, ruta, "
            "huella_sha256, impresora, modelo, hojas, caras, copias, puntos, legibilidad, "
            "copia_ruta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ahora.isoformat(timespec="seconds"), _docente(), alumno_id,
             None if grupo is None else grupo.id, _en_una_linea(procedencia.titulo),
             procedencia.ruta, huella, entrega.impresora, entrega.modelo, entrega.hojas,
             entrega.caras, entrega.copias, entrega.puntos, procedencia.legibilidad, copia))
        if copia is not None:
            _guardar_copia(copia, entrega.datos)
    return cursor.lastrowid


def _docente() -> str:
    try:
        return getpass.getuser()
    except OSError:
        return ""


def _en_una_linea(texto: str) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in texto).split())


def _guardar_copia(nombre: str, datos: bytes) -> None:
    ruta = carpeta_copias() / nombre
    if ruta.is_file() and ruta.read_bytes() == datos:
        return
    ruta.parent.mkdir(parents=True, exist_ok=True)
    escribir_seguro(ruta, datos)


def consultar(base: sqlite3.Connection, filtros: Filtros = Filtros()) -> list[Anotacion]:
    """Las anotaciones que cumplen todos los filtros, primero las últimas."""
    desde, hasta = filtros.desde, filtros.hasta
    filas = base.execute(_CONSULTA, {
        "desde": desde and desde.isoformat(),
        "siguiente": hasta and (hasta + timedelta(days=1)).isoformat(),
        "alumno": filtros.alumno_id, "grupo": filtros.grupo_id,
        "asignatura": filtros.asignatura, "impresora": filtros.impresora})
    return [_leer(fila) for fila in filas]


def _leer(fila: sqlite3.Row) -> Anotacion:
    grupo = None
    if fila["grupo_id"] is not None:
        grupo = Grupo(fila["nombre"], fila["curso"], fila["asignatura"], bool(fila["archivado"]),
                      fila["grupo_id"])
    return Anotacion(
        fila["id"], datetime.fromisoformat(fila["fecha_iso"]), fila["docente"], fila["alumno_id"],
        fila["nombre_o_alias"] or "", grupo, fila["titulo"], fila["ruta"], fila["huella_sha256"],
        fila["impresora"], fila["modelo"], fila["hojas"], fila["caras"], fila["copias"],
        fila["puntos"], fila["legibilidad"], fila["copia_ruta"])


def totales(anotaciones: Iterable[Anotacion], por: Agrupacion) -> list[Total]:
    """Hojas de cada mes, en orden, o de cada grupo o asignatura, primero el que más gasta."""
    sumas: dict[str, Total] = {}
    for anotacion in anotaciones:
        clave = _clave(anotacion, por)
        antes = sumas.get(clave, Total(clave, 0, 0))
        sumas[clave] = Total(clave, antes.entregas + 1, antes.hojas + anotacion.hojas)
    if por is Agrupacion.MES:
        return sorted(sumas.values(), key=lambda t: t.clave)
    return sorted(sumas.values(), key=lambda t: (-t.hojas, t.clave))


def _clave(anotacion: Anotacion, por: Agrupacion) -> str:
    if por is Agrupacion.MES:
        return f"{anotacion.fecha:%Y-%m}"
    if anotacion.grupo is None:
        return ""
    return anotacion.grupo.asignatura if por is Agrupacion.ASIGNATURA else anotacion.grupo.texto()


def leer_copia(anotacion: Anotacion) -> bytes:
    """Los mismos bytes que se entregaron, con los trabajos seguidos. Lanza `ErrorAula` u `OSError`."""
    if anotacion.copia is None:
        raise ErrorAula(M_("De esta impresión no se guardó la copia exacta."))
    datos = (carpeta_copias() / f"{anotacion.huella}.ibe").read_bytes()
    if hashlib.sha256(datos).hexdigest() != anotacion.huella:
        raise ErrorAula(M_("La copia exacta está dañada y no se puede volver a imprimir."))
    return datos


def borrar_anteriores(base: sqlite3.Connection, meses: int | None, hoy: date) -> int:
    """Borra lo anterior a `limite_de`, con las copias que ya no usa nadie. Dice cuántas filas.

    Si no se puede borrar algún archivo (`OSError`), la base no cambia y se puede repetir.
    """
    limite = limite_de(hoy, meses).isoformat()
    with transaccion(base):
        copias: Sequence[sqlite3.Row] = base.execute(
            "SELECT DISTINCT copia_ruta FROM registro WHERE fecha_iso < ? "
            "AND copia_ruta IS NOT NULL AND copia_ruta NOT IN (SELECT copia_ruta FROM registro "
            "WHERE fecha_iso >= ? AND copia_ruta IS NOT NULL)", (limite, limite)).fetchall()
        borradas = base.execute("DELETE FROM registro WHERE fecha_iso < ?", (limite,)).rowcount
        borrar_copias(fila[0] for fila in copias)
    return borradas


def inicio_de_curso(dia: date) -> date:
    """El 1 de septiembre en que empezó el curso de ese día."""
    return date(dia.year - (dia.month < _MES_INICIO_CURSO), _MES_INICIO_CURSO, 1)


def limite_de(dia: date, meses: int | None) -> date:
    """Primer día que se conserva: el mismo de hace `meses` meses, o el último de ese mes.

    Sin `meses`, el primero del curso.
    """
    if meses is None:
        return inicio_de_curso(dia)
    if meses < 1:
        raise ErrorAula(M_("El registro se conserva al menos un mes."))
    ano, mes = divmod(dia.year * 12 + dia.month - 1 - meses, 12)
    if ano < 1:
        raise ErrorAula(M_("Son demasiados meses."))
    return date(ano, mes + 1, min(dia.day, monthrange(ano, mes + 1)[1]))
