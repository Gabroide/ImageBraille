"""Alumnado: esquema y migración, borrado con su rastro, exportación y trabajos para un alumno."""

import json
import re
import sqlite3
from pathlib import Path

import pytest

from imabraille.gui.aula.dialogo_alumnado import texto_borrado
from imabraille.i18n import contenido
from imabraille.nucleo.aula.alumnado import (
    MAX_NOTAS, Alumno, Grupo, borrar_alumno, exportar_alumno, guardar_alumno, guardar_grupo,
    leer_alumnos, leer_grupos, rastro_de,
)
from imabraille.nucleo.aula.base_datos import (
    VERSION, ErrorAula, carpeta_copias, conectar, ruta_base, transaccion,
)
from imabraille.nucleo.aula.destinatario import adaptar, leer_destinatarios, nombrar
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import texto_a_paginas
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

REFERENCIA = Path(__file__).parents[1] / "docs" / "REFERENCIA_8.md"
PAGINA = Pagina.desde_formato("A4")


def _esquema(base: sqlite3.Connection) -> dict[str, list[str]]:
    tablas = [f[0] for f in base.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    return {t: [f["name"] for f in base.execute(f"PRAGMA table_info({t})")] for t in tablas}


def _clase() -> tuple[Alumno, Alumno]:
    with conectar() as base:
        grupo = guardar_grupo(base, Grupo("3.º ESO B", asignatura="Matemáticas"))
        ana = guardar_alumno(base, Alumno("Ana", grupo, notas="Prefiere hojas sueltas"))
        return ana, guardar_alumno(base, Alumno("Luis", grupo, Tabla.ESPANOL_CONTRAIDO, "experto"))


def _anotar(base: sqlite3.Connection, alumno: Alumno | None, copia: str | None = None) -> None:
    base.execute(
        "INSERT INTO registro (fecha_iso, docente, alumno_id, titulo, ruta, huella_sha256, "
        "impresora, modelo, hojas, caras, copias, puntos, copia_ruta) "
        "VALUES ('2026-12-22T10:00', 'x', ?, 'Ficha', '', '', '', '', 1, 1, 1, 9, ?)",
        (alumno and alumno.id, copia))
    if copia:
        carpeta_copias().mkdir(exist_ok=True)
        (carpeta_copias() / Path(copia).name).write_bytes(b"x")


def test_esquema_igual_que_la_referencia() -> None:
    """Privacidad: ningún campo fuera de la lista."""
    escrito = re.findall(r"^- `(\w+)\((.+)\)`$", REFERENCIA.read_text(encoding="utf-8"), re.M)
    esperado = {t: [c.split()[0] for c in campos.split(", ")] for t, campos in escrito}
    assert set(esperado) == {"grupos", "alumnos", "registro"}
    with conectar() as base:
        assert _esquema(base) == esperado
        assert base.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_migracion_desde_la_version_0_y_futura() -> None:
    ruta = ruta_base()
    ruta.parent.mkdir(parents=True)
    sqlite3.connect(ruta).close()
    for _vez in range(2):  # la segunda no cambia nada
        with conectar() as base:
            assert base.execute("PRAGMA user_version").fetchone()[0] == VERSION
            assert "registro" in _esquema(base)
    with conectar() as base:
        base.execute(f"PRAGMA user_version={VERSION + 1}")
    with pytest.raises(ErrorAula, match="más reciente"), conectar():
        pass


def test_base_danada() -> None:
    ruta_base().parent.mkdir(parents=True)
    ruta_base().write_bytes(b"no es una base de datos" * 50)
    with pytest.raises(ErrorAula, match="No se puede usar"), conectar():
        pass


def test_transaccion_entera_o_nada() -> None:
    _clase()
    with conectar() as base:
        with pytest.raises(RuntimeError), transaccion(base):
            base.execute("DELETE FROM alumnos")
            raise RuntimeError
        assert len(leer_alumnos(base)) == 2


def test_crear_editar_y_archivar() -> None:
    ana, luis = _clase()
    assert ana.fila() == "Ana, 3.º ESO B, braille integral, perfil intermedio"
    assert "perfil intermedi" in ana.fila().en(contenido("ca"))
    assert ana.grupo.fila(1) == "3.º ESO B, Matemáticas, 1 alumno"
    with conectar() as base:
        guardar_alumno(base, Alumno("  Ana   M. ", ana.grupo, Tabla.CATALAN, id=ana.id))
        assert [(a.nombre, a.tabla) for a in leer_alumnos(base)] == [
            ("Ana M.", Tabla.CATALAN), ("Luis", Tabla.ESPANOL_CONTRAIDO)]
        with pytest.raises(ErrorAula, match="Ya hay alguien"):
            guardar_alumno(base, Alumno("LUÍS", ana.grupo))
        with pytest.raises(ErrorAula, match="Ya existe el grupo"):
            guardar_grupo(base, Grupo("3.º eso b", asignatura="matematicas"))
        assert [nombrar(d) for d in leer_destinatarios()][0] == "Grupo 3.º ESO B, Matemáticas"
        archivado = guardar_grupo(
            base, Grupo("3.º ESO B", asignatura="Matemáticas", archivado=True, id=ana.grupo.id))
        assert leer_grupos(base) == [archivado]
        assert archivado.fila(2).endswith("2 alumnos, archivado")
    assert leer_destinatarios() == []
    for datos in ({"nombre": " "}, {"nombre": "a", "notas": "x" * (MAX_NOTAS + 1)},
                  {"nombre": "a", "perfil": "otro"}):
        with pytest.raises(ErrorAula):
            Alumno(grupo=ana.grupo, **datos)


def test_sin_alumnado_no_se_crea_la_base() -> None:
    assert leer_destinatarios() == [] and not ruta_base().exists()


def test_borrar_un_alumno_borra_su_rastro() -> None:
    ana, luis = _clase()
    with conectar() as base:
        _anotar(base, ana, "suya.ibe")
        _anotar(base, ana, "de los dos.ibe")
        _anotar(base, luis, "de los dos.ibe")
        _anotar(base, None, "de nadie.ibe")
        rastro = rastro_de(base, ana.id)
        assert rastro.anotaciones == 2 and rastro.copias == ("suya.ibe",)
        assert "2 anotaciones" in texto_borrado(ana, rastro)
        assert "1 copia exacta" in texto_borrado(ana, rastro)
        borrar_alumno(base, ana.id)
        assert leer_alumnos(base) == [luis]
        quedan = [f[0] for f in base.execute("SELECT alumno_id FROM registro ORDER BY id")]
        assert quedan == [luis.id, None]
    assert {r.name for r in carpeta_copias().iterdir()} == {"de los dos.ibe", "de nadie.ibe"}
    assert "Prefiere".encode() not in ruta_base().read_bytes()


def test_si_falla_el_borrado_no_cambia_nada(monkeypatch: pytest.MonkeyPatch) -> None:
    ana, _luis = _clase()

    def fallar(*_a: object, **_k: object) -> None:
        raise PermissionError

    with conectar() as base:
        _anotar(base, ana, "suya.ibe")
        monkeypatch.setattr(Path, "unlink", fallar)
        with pytest.raises(PermissionError):
            borrar_alumno(base, ana.id)
        assert ana in leer_alumnos(base) and rastro_de(base, ana.id).anotaciones == 1


def test_exportar_los_datos(tmp_path: Path) -> None:
    ana, luis = _clase()
    ruta = tmp_path / "ana.json"
    with conectar() as base:
        _anotar(base, ana)
        _anotar(base, luis)
        exportar_alumno(base, ana, ruta)
    texto = ruta.read_text(encoding="utf-8")
    datos = json.loads(texto)
    assert "3.º ESO B" in texto and "Luis" not in texto
    assert datos["nombre_o_alias"] == "Ana" and datos["tabla_braille"] == "Español"
    assert datos["notas"] == "Prefiere hojas sueltas"
    assert [f["titulo"] for f in datos["registro"]] == ["Ficha"]


def test_trabajo_para_un_alumno() -> None:
    _ana, luis = _clase()
    ancho, alto = PAGINA.caracteres_por_linea, PAGINA.lineas_por_pagina
    largo = "para que la gente del pueblo pueda leer con los demás " * 40
    paginas = texto_a_paginas(largo, Tabla.ESPANOL, ancho, alto)
    grafica = PaginaGrafica(MallaPuntos(PAGINA))
    adaptado = adaptar([[*paginas, grafica]], luis, PAGINA)
    contraido = texto_a_paginas(largo, Tabla.ESPANOL_CONTRAIDO, ancho, alto)
    assert adaptado.documentos == [[*contraido, grafica]] and len(contraido) < len(paginas)
    assert f"antes, {len(paginas) + 1} páginas; ahora, {len(contraido) + 1}." in adaptado.aviso

    corto = texto_a_paginas("para que", Tabla.ESPANOL, ancho, alto)
    assert adaptar([corto], luis, PAGINA).aviso == (
        "Perfil experto. Texto en braille contraído. La paginación no cambia.")
    a_mano = [PaginaTexto.desde_lineas([(1, 2)])]
    conservado = adaptar([a_mano], luis, PAGINA)
    assert conservado.documentos == [a_mano] and "conserva su tabla" in conservado.aviso
    assert adaptar([[grafica]], luis, PAGINA).aviso == "Perfil experto."
