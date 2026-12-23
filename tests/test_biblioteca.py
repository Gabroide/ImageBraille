"""Biblioteca compartida: almacén, versiones, papelera, índice, búsqueda y solo lectura."""

import json
import subprocess
import sys
import zipfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.biblioteca.almacen import MAX_RUTA, Almacen
from imabraille.nucleo.biblioteca.busqueda import Filtros, Orden, buscar
from imabraille.nucleo.biblioteca.contenido import paginas_de
from imabraille.nucleo.biblioteca.entrada import DatosEntrada, Entrada, ErrorBiblioteca, TipoEntrada
from imabraille.nucleo.biblioteca.indice import Indice, ruta_indice
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura
from imabraille.nucleo.imagen import decodificar_imagen
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.serializacion import escribir_seguro

PAGINA = Pagina.desde_formato("A4")
FICHA = Ficha(Cabecera("Repaso"), (Ejercicio("Suma dos y dos.", lineas_respuesta=2),), PAGINA)


@pytest.fixture
def almacen(tmp_path: Path) -> Almacen:
    (tmp_path / "biblioteca").mkdir()
    return Almacen(tmp_path / "biblioteca")


@pytest.fixture
def indice(almacen: Almacen) -> Indice:
    return Indice(almacen)


def _titulos(entradas: list[Entrada]) -> list[str]:
    return [e.datos.titulo for e in entradas]


def _buscar(indice: Indice, texto: str = "", **filtros: str) -> list[str]:
    indice.actualizar()
    return _titulos(buscar(indice, texto, Filtros(**filtros)))


def test_crear_y_buscar_sin_tildes(almacen: Almacen, indice: Indice) -> None:
    creada = almacen.crear(DatosEntrada(
        "Función cuadrática", "Vértice y cortes", "Matemáticas", "3.º ESO", "Funciones",
        ("Parábola", "parabola", " "), "Marta"), FICHA)
    almacen.crear(DatosEntrada("Mapa de España", asignatura="Geografía"), FICHA)
    assert creada.datos.etiquetas == ("Parábola",)
    for texto in ("funcion", "CUADRÁ func", "vertice", "parabola", "«función»"):
        assert _buscar(indice, texto) == ["Función cuadrática"], texto
    for texto in ("derivada", "función mapa", "¿?", '" OR NEAR('):
        assert _buscar(indice, texto) == [], texto
    assert almacen.leer(creada.id) == creada
    assert almacen.abrir(creada) == FICHA


def test_filtros_y_orden(almacen: Almacen, indice: Indice) -> None:
    almacen.crear(DatosEntrada("Triángulo", "Sirve para el mapa", curso="1.º", tema="Áreas"), FICHA)
    almacen.crear(DatosEntrada(
        "Mapa", asignatura="Geografía", etiquetas=("relieve", "ríos"), idioma="gl",
        perfil="experto"), FICHA)
    almacen.crear(DatosEntrada("Río", descripcion="Un mapa del Ebro"), FICHA)
    assert _buscar(indice) == ["Río", "Mapa", "Triángulo"]
    assert _buscar(indice, "mapa")[0] == "Mapa"  # el título pesa más
    assert _titulos(buscar(indice, "mapa", orden=Orden.FECHA)) == ["Río", "Mapa", "Triángulo"]
    for filtros in (
        {"asignatura": "geografia"}, {"etiqueta": "RIOS"}, {"idioma": "gl"}, {"perfil": "experto"}):
        assert _buscar(indice, **filtros) == ["Mapa"], filtros
    assert _buscar(indice, curso="1.º", tema="areas") == ["Triángulo"]
    assert _buscar(indice, "ebro", idioma="gl") == []


def test_versiones(almacen: Almacen, indice: Indice) -> None:
    primera = almacen.crear(DatosEntrada("Función lineal"), FICHA)
    segunda = almacen.versionar(primera, DatosEntrada("Función afín"), FICHA)
    assert (segunda.version, segunda.anterior) == (2, primera.id)
    assert _buscar(indice, "funcion") == ["Función afín"]
    assert _buscar(indice, "lineal") == []
    assert almacen.leer(primera.id) == primera
    # Dos docentes cambian la misma: quedan las dos, y borrar una no quita la historia de la otra.
    otra = almacen.versionar(primera, DatosEntrada("Función constante"), FICHA)
    assert sorted(_buscar(indice, "funcion")) == ["Función afín", "Función constante"]
    almacen.borrar(segunda)
    assert almacen.ids() == {primera.id, otra.id}
    almacen.borrar(otra)
    assert almacen.ids() == set()
    assert _buscar(indice) == []


def test_dos_docentes_a_la_vez(almacen: Almacen, indice: Indice) -> None:
    docentes = [almacen, Almacen(almacen.carpeta)]

    def crear(n: int) -> Entrada:
        return docentes[n % 2].crear(DatosEntrada(f"Trabajo {n}", autor=f"Docente {n % 2}"), FICHA)

    with ThreadPoolExecutor(8) as hilos:
        creadas = list(hilos.map(crear, range(20)))
    assert almacen.ids() == {e.id for e in creadas}
    assert sorted(_buscar(indice)) == sorted(f"Trabajo {n}" for n in range(20))
    assert {p.name for p in almacen.carpeta.iterdir()} == almacen.ids()  # sin restos


def test_papelera(almacen: Almacen, indice: Indice) -> None:
    ahora = datetime(2026, 1, 10, 12)
    antigua, reciente, viva = (
        almacen.crear(DatosEntrada(t), FICHA) for t in ("Antigua", "Reciente", "Viva"))
    almacen.borrar(antigua, ahora)
    almacen.borrar(reciente, ahora + timedelta(days=10))
    almacen.borrar(reciente, ahora)  # otra persona ya la había borrado
    ajena = almacen.carpeta / "_papelera" / "notas"
    ajena.mkdir()
    assert _buscar(indice) == ["Viva"]
    assert almacen.vaciar_papelera(ahora + timedelta(days=29)) == 0
    assert almacen.vaciar_papelera(ahora + timedelta(days=30)) == 1
    quedan = {p.name.rpartition("_")[2] for p in ajena.parent.iterdir()}
    assert quedan == {"notas", reciente.id}
    assert almacen.ids() == {viva.id}


def test_restos_de_una_escritura_cortada(almacen: Almacen, indice: Indice) -> None:
    resto = almacen.carpeta / "00000000-0000-0000-0000-000000000001.abcdef01.tmp"
    resto.mkdir()
    (resto / "entrada.json").write_text("{")
    assert _buscar(indice) == []
    almacen.vaciar_papelera()
    assert resto.exists()  # puede que otro equipo la esté escribiendo
    almacen.vaciar_papelera(datetime.now() + timedelta(days=2))
    assert not resto.exists()


def test_indice_incremental(
    almacen: Almacen, indice: Indice, monkeypatch: pytest.MonkeyPatch
) -> None:
    una = almacen.crear(DatosEntrada("Una"), FICHA)
    assert indice.actualizar().nuevas == 1
    dos = almacen.crear(DatosEntrada("Dos"), FICHA)
    leidas = []
    leer = almacen.leer
    monkeypatch.setattr(almacen, "leer", lambda id_: leidas.append(id_) or leer(id_))
    assert indice.actualizar().nuevas == 1
    assert leidas == [dos.id]
    almacen.borrar(una)
    cambios = indice.actualizar()
    assert (cambios.nuevas, cambios.quitadas) == (0, 1)


def test_indice_que_falta_o_esta_danado(almacen: Almacen, indice: Indice) -> None:
    almacen.crear(DatosEntrada("Una"), FICHA)
    ruta = ruta_indice(almacen.carpeta)
    assert not ruta.is_relative_to(almacen.carpeta)
    assert _buscar(indice) == ["Una"]
    ruta.unlink()
    assert _buscar(indice) == ["Una"]
    ruta.write_bytes(b"esto no es una base de datos" * 100)
    assert _buscar(indice) == ["Una"]


def test_entrada_danada_no_impide_las_demas(almacen: Almacen, indice: Indice) -> None:
    mala, _ = (almacen.crear(DatosEntrada(t), FICHA) for t in ("Mala", "Buena"))
    ruta = almacen.carpeta / mala.id / "entrada.json"
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    ruta.write_text(json.dumps(contenido | {"esquema": 99}), encoding="utf-8")
    assert indice.actualizar().danadas == (mala.id,)
    assert _buscar(indice) == ["Buena"]
    with pytest.raises(ErrorBiblioteca, match="más nueva"):
        almacen.leer(mala.id)
    contenido["entrada"]["datos"]["alumno"] = "Ana"
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    with pytest.raises(ErrorBiblioteca, match="dañada.*alumno"):
        almacen.leer(mala.id)


def test_red_caida_conserva_el_indice(almacen: Almacen, indice: Indice) -> None:
    almacen.crear(DatosEntrada("Una"), FICHA)
    indice.actualizar()
    almacen.carpeta.rename(almacen.carpeta.with_name("desconectada"))
    with pytest.raises(ErrorBiblioteca, match="No se puede usar la biblioteca"):
        indice.actualizar()
    assert _titulos(buscar(indice, "una")) == ["Una"]


def test_ficha_de_un_alumno_guarda_la_plantilla(almacen: Almacen) -> None:
    alumno = Alumno("Zenobia Quintanar", Grupo("3 B"), Tabla.CATALAN)
    de_alumno = componer(FICHA, alumno=alumno)
    creada = almacen.crear(DatosEntrada("Repaso"), FICHA)
    assert creada.tipo is TipoEntrada.FICHA
    assert paginas_de(almacen.abrir(creada), Tabla.ESPANOL) == tuple(componer(FICHA))
    assert tuple(de_alumno) != tuple(componer(FICHA))
    carpeta = almacen.carpeta / creada.id
    assert {p.name for p in carpeta.iterdir()} == {
        "entrada.json", "ficha.imaficha", "miniatura.png"}
    with zipfile.ZipFile(carpeta / "ficha.imaficha") as archivo:
        textos = [archivo.read(n).decode("utf-8") for n in archivo.namelist()]
    textos.append((carpeta / "entrada.json").read_text(encoding="utf-8"))
    assert not any("alumn" in t.casefold() or "Zenobia" in t for t in textos)


def test_proyecto_y_miniatura(almacen: Almacen) -> None:
    figura = EstadoFigura((DatosElemento("circunferencia", {
        "centro": "O = 0; 0", "radio": "3"}),), DatosPlano(), PAGINA, Tabla.ESPANOL)
    creada = almacen.crear(DatosEntrada("Circunferencia"), figura)
    assert creada.tipo is TipoEntrada.PROYECTO
    assert almacen.abrir(creada) == figura
    imagen = decodificar_imagen(almacen.leer_miniatura(creada), "miniatura")
    assert imagen.shape == (594, 420, 3)
    assert 0 < np.count_nonzero(imagen < 128) < imagen.size / 4


@pytest.fixture
def protegida(almacen: Almacen) -> Iterator[Path]:
    """La carpeta de la biblioteca, sin permiso para crear nada en ella."""
    if sys.platform != "win32":
        pytest.skip("usa los permisos de Windows")
    almacen.crear(DatosEntrada("Función"), FICHA)
    todos = "*S-1-1-0"
    subprocess.run(
        ["icacls", almacen.carpeta, "/deny", f"{todos}:(OI)(CI)(WD,AD)"], check=True,
        capture_output=True)
    yield almacen.carpeta
    subprocess.run(
        ["icacls", almacen.carpeta, "/remove:d", todos], check=True, capture_output=True)


def test_solo_lectura(protegida: Path) -> None:
    almacen = Almacen(protegida)
    assert almacen.solo_lectura
    indice = Indice(almacen)
    assert _buscar(indice, "funcion") == ["Función"]
    entrada = buscar(indice)[0]
    assert almacen.abrir(entrada) == FICHA
    for orden in (
        lambda: almacen.crear(DatosEntrada("Otra"), FICHA), lambda: almacen.borrar(entrada),
        lambda: almacen.versionar(entrada, DatosEntrada("Otra"), FICHA)):
        with pytest.raises(ErrorBiblioteca, match="solo lectura.*permiso de escritura"):
            orden()
    assert almacen.vaciar_papelera() == 0
    with pytest.raises(PermissionError):  # y no se queda esperando
        escribir_seguro(protegida / "x.txt", b"x")


def test_carpeta_no_valida(tmp_path: Path) -> None:
    with pytest.raises(ErrorBiblioteca, match="no existe"):
        Almacen(tmp_path / "falta")
    with pytest.raises(ErrorBiblioteca, match="demasiado larga"):
        Almacen(tmp_path / ("a" * MAX_RUTA))


@pytest.mark.parametrize("datos", [
    {"titulo": " "}, {"titulo": "a" * 121}, {"titulo": "a", "idioma": "xx"},
    {"titulo": "a", "perfil": "xx"}, {"titulo": "a", "legibilidad": 101},
    {"titulo": "a", "etiquetas": tuple(map(str, range(21)))}])
def test_datos_no_validos(datos: dict) -> None:
    with pytest.raises(ErrorBiblioteca):
        DatosEntrada(**datos)


@pytest.mark.parametrize("cambio", [
    {"id": "../fuera"}, {"version": 2}, {"anterior": "x", "version": 2}, {"fecha": "ayer"},
    {"fecha": "2026-01-01T10:00:00"}])
def test_entrada_no_valida(cambio: dict) -> None:
    valida = {
        "id": "00000000-0000-0000-0000-000000000001", "tipo": TipoEntrada.FICHA,
        "datos": DatosEntrada("a"), "fecha": "2026-01-01T10:00:00+01:00"}
    Entrada(**valida)
    with pytest.raises(ErrorBiblioteca):
        Entrada(**valida | cambio)
