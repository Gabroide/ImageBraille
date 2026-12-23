"""Grupos y alumnos: lo mínimo para preparar su material."""

import json
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path

from imabraille.i18n import MN_, M_, Mensaje, N_, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.comparacion import sin_tildes
from imabraille.nucleo.legibilidad.perfiles import NOMBRES, PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.serializacion import escribir_seguro

from .base_datos import ErrorAula, borrar_copias, transaccion

MAX_NOMBRE = 80
MAX_NOTAS = 200
# Cómo se dice la tabla en la fila de un alumno.
BRAILLE = {
    Tabla.ESPANOL: N_("braille integral"),
    Tabla.ESPANOL_CONTRAIDO: N_("braille contraído"),
    Tabla.CATALAN: N_("braille en catalán"),
    Tabla.EUSKERA: N_("braille en euskera"),
    Tabla.GALLEGO: N_("braille en gallego"),
}


def _limpiar(objeto: object, maximos: dict[str, int]) -> None:
    """Quita los blancos sobrantes de los textos y comprueba su longitud."""
    for campo, maximo in maximos.items():
        texto = " ".join(getattr(objeto, campo).split())
        if len(texto) > maximo:
            raise ErrorAula(M_(
                "Hay un texto de {largo} caracteres y caben {maximo}. Acórtelo.",
                largo=len(texto), maximo=maximo))
        object.__setattr__(objeto, campo, texto)
    if not objeto.nombre:
        raise ErrorAula(M_("Escriba el nombre."))


@dataclass(frozen=True)
class Grupo:
    """Grupo de alumnos. Sin `id` mientras no se ha guardado."""

    nombre: str
    curso: str = ""
    asignatura: str = ""
    archivado: bool = False
    id: int | None = None

    def __post_init__(self) -> None:
        _limpiar(self, dict.fromkeys(("nombre", "curso", "asignatura"), MAX_NOMBRE))

    def texto(self) -> Mensaje:
        """«3.º ESO B, 3.º, Matemáticas»."""
        return unir(filter(None, (self.nombre, self.curso, self.asignatura)), ", ")

    def fila(self, alumnos: int) -> Mensaje:
        """El texto con el número de alumnos y si está archivado."""
        partes = [self.texto(), MN_("{n} alumno", "{n} alumnos", alumnos)]
        return unir([*partes, M_("archivado")] if self.archivado else partes, ", ")


@dataclass(frozen=True)
class Alumno:
    """Alumno con la tabla y el perfil de su material. Sin `id` mientras no se ha guardado."""

    nombre: str  # o alias
    grupo: Grupo
    tabla: Tabla = Tabla.ESPANOL
    perfil: str = PERFIL_PREDETERMINADO
    notas: str = ""
    id: int | None = None

    def __post_init__(self) -> None:
        _limpiar(self, {"nombre": MAX_NOMBRE, "notas": MAX_NOTAS})
        if self.perfil not in PERFILES:
            raise ErrorAula(M_("Perfil de lector desconocido: «{perfil}».", perfil=self.perfil))

    def fila(self) -> Mensaje:
        """«Ana, 3.º ESO B, braille integral, perfil intermedio»."""
        return unir((
            self.nombre, self.grupo.nombre, M_(BRAILLE[self.tabla]),
            M_("perfil {perfil}", perfil=M_(NOMBRES[self.perfil]))), ", ")


@dataclass(frozen=True)
class Rastro:
    """Lo que hay de un alumno en el registro de impresiones."""

    anotaciones: int
    copias: tuple[str, ...]  # las que no comparte con nadie


def leer_grupos(base: sqlite3.Connection) -> list[Grupo]:
    """Los grupos por orden alfabético; los archivados, al final."""
    grupos = [
        Grupo(f["nombre"], f["curso"], f["asignatura"], bool(f["archivado"]), f["id"])
        for f in base.execute("SELECT * FROM grupos")]
    return sorted(grupos, key=lambda g: (g.archivado, sin_tildes(g.texto())))


def leer_alumnos(base: sqlite3.Connection) -> list[Alumno]:
    """Todos los alumnos, por orden alfabético."""
    grupos = {grupo.id: grupo for grupo in leer_grupos(base)}
    alumnos = [
        Alumno(f["nombre_o_alias"], grupos[f["grupo_id"]], _tabla(f["tabla_braille"]),
               f["perfil_lector"], f["notas"], f["id"])
        for f in base.execute("SELECT * FROM alumnos")]
    return sorted(alumnos, key=lambda a: sin_tildes(a.nombre))


def _tabla(nombre: str) -> Tabla:
    try:
        return Tabla[nombre]
    except KeyError:
        raise ErrorAula(M_("Tabla braille desconocida: «{tabla}».", tabla=nombre)) from None


def guardar_grupo(base: sqlite3.Connection, grupo: Grupo) -> Grupo:
    """Crea el grupo o, si ya tiene `id`, lo cambia. También sirve para archivarlo."""
    datos = (grupo.nombre, grupo.curso, grupo.asignatura, grupo.archivado)
    with transaccion(base):
        if any(sin_tildes(otro.texto()) == sin_tildes(grupo.texto()) and otro.id != grupo.id
               for otro in leer_grupos(base)):
            raise ErrorAula(M_("Ya existe el grupo «{grupo}».", grupo=grupo.texto()))
        if grupo.id is not None:
            base.execute(
                "UPDATE grupos SET nombre=?, curso=?, asignatura=?, archivado=? WHERE id=?",
                (*datos, grupo.id))
            return grupo
        cursor = base.execute(
            "INSERT INTO grupos (nombre, curso, asignatura, archivado) VALUES (?, ?, ?, ?)", datos)
        return replace(grupo, id=cursor.lastrowid)


def guardar_alumno(base: sqlite3.Connection, alumno: Alumno) -> Alumno:
    """Crea el alumno o, si ya tiene `id`, lo cambia."""
    datos = (alumno.grupo.id, alumno.nombre, alumno.tabla.name, alumno.perfil, alumno.notas)
    with transaccion(base):
        # Solo se distinguen por el nombre, que es lo que lee el lector de pantalla.
        if any(sin_tildes(otro.nombre) == sin_tildes(alumno.nombre)
               and otro.grupo.id == alumno.grupo.id and otro.id != alumno.id
               for otro in leer_alumnos(base)):
            raise ErrorAula(M_(
                "Ya hay alguien llamado «{nombre}» en el grupo «{grupo}». Añada una inicial "
                "o use un alias.", nombre=alumno.nombre, grupo=alumno.grupo.nombre))
        if alumno.id is not None:
            base.execute(
                "UPDATE alumnos SET grupo_id=?, nombre_o_alias=?, tabla_braille=?, "
                "perfil_lector=?, notas=? WHERE id=?", (*datos, alumno.id))
            return alumno
        cursor = base.execute(
            "INSERT INTO alumnos (grupo_id, nombre_o_alias, tabla_braille, perfil_lector, notas) "
            "VALUES (?, ?, ?, ?, ?)", datos)
        return replace(alumno, id=cursor.lastrowid)


def rastro_de(base: sqlite3.Connection, alumno_id: int) -> Rastro:
    """Lo que se borrará del registro con el alumno."""
    anotaciones = base.execute(
        "SELECT COUNT(*) FROM registro WHERE alumno_id=?", (alumno_id,)).fetchone()[0]
    copias = base.execute(
        "SELECT DISTINCT copia_ruta FROM registro WHERE alumno_id=? AND copia_ruta IS NOT NULL "
        "AND copia_ruta NOT IN (SELECT copia_ruta FROM registro WHERE copia_ruta IS NOT NULL "
        "AND alumno_id IS NOT ?)", (alumno_id, alumno_id))
    return Rastro(anotaciones, tuple(fila[0] for fila in copias))


def borrar_alumno(base: sqlite3.Connection, alumno_id: int) -> None:
    """Borra al alumno, sus anotaciones del registro y sus copias exactas.

    Si no se puede borrar algún archivo (`OSError`), la base no cambia y se puede repetir.
    """
    with transaccion(base):
        copias = rastro_de(base, alumno_id).copias
        base.execute("DELETE FROM registro WHERE alumno_id=?", (alumno_id,))
        base.execute("DELETE FROM alumnos WHERE id=?", (alumno_id,))
        borrar_copias(copias)


def exportar_alumno(base: sqlite3.Connection, alumno: Alumno, ruta: Path) -> None:
    """Escribe en un JSON legible todo lo que se guarda del alumno (`OSError` si no se puede)."""
    registro = [dict(fila) for fila in base.execute(
        "SELECT * FROM registro WHERE alumno_id=? ORDER BY fecha_iso", (alumno.id,))]
    datos = {
        "nombre_o_alias": alumno.nombre,
        "grupo": {
            "nombre": alumno.grupo.nombre, "curso": alumno.grupo.curso,
            "asignatura": alumno.grupo.asignatura},
        "tabla_braille": alumno.tabla.nombre,
        "perfil_lector": alumno.perfil,
        "notas": alumno.notas,
        "registro": registro,
    }
    escribir_seguro(ruta, json.dumps(datos, ensure_ascii=False, indent=2).encode("utf-8"))
