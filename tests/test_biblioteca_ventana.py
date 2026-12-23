"""Biblioteca sin ventana: filas, recuento, valores propuestos al guardar y retardo al buscar."""

import json
import threading
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from imabraille.gui.aula.buscador import Buscador, Resultado
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.busqueda import Filtros, Orden, valores
from imabraille.nucleo.biblioteca.entrada import (
    MAXIMOS, DatosEntrada, Entrada, ErrorBiblioteca, TipoEntrada,
)
from imabraille.nucleo.biblioteca.filas import (
    contar_resultados, describir_acceso, describir_entrada, fila_entrada, preguntar_borrado,
)
from imabraille.nucleo.biblioteca.paquetes import exportar, importar
from imabraille.nucleo.biblioteca.propuesta import (
    Trabajo, autor_de, proponer, separar_etiquetas, tabla_de,
)
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.configuracion import (
    Configuracion, OpcionesBiblioteca, cargar_configuracion, guardar_configuracion,
)
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura
from imabraille.nucleo.pagina import Pagina

PAGINA = Pagina.desde_formato("A4")
FICHA = Ficha(
    Cabecera("Repaso", "Matemáticas", "3.º ESO"), (Ejercicio("Suma dos y dos."),), PAGINA)
FIGURA = EstadoFigura(
    (DatosElemento("circunferencia", {"centro": "O = 0; 0", "radio": "3"}),), DatosPlano(),
    PAGINA, Tabla.GALLEGO)
MAPA = DatosEntrada(
    "Mapa de España", "Con los ríos", "Geografía", "1.º ESO", "Relieve", ("ríos", "mapas"),
    "Marta", legibilidad=84)
HOY = date(2026, 5, 1)


def _entrada(
    datos: DatosEntrada = MAPA, tipo: TipoEntrada = TipoEntrada.PROYECTO, anio: int = 2026
) -> Entrada:
    fecha = datetime(anio, 3, 12, 12).astimezone().isoformat()
    return Entrada("00000000-0000-0000-0000-000000000001", tipo, datos, fecha)


@pytest.fixture
def almacen(tmp_path: Path) -> Almacen:
    (tmp_path / "biblioteca").mkdir()
    return Almacen(tmp_path / "biblioteca")


# Filas.
def test_fila() -> None:
    assert fila_entrada(_entrada(), HOY) == (
        "Mapa de España, Geografía, 1.º ESO, perfil intermedio, legibilidad 84, de Marta, "
        "12 de marzo")
    assert fila_entrada(_entrada(DatosEntrada("Repaso"), TipoEntrada.FICHA, 2025), HOY) == (
        "Repaso, ficha, perfil intermedio, 12 de marzo de 2025")


def test_detalles() -> None:
    assert describir_entrada(_entrada(), HOY).splitlines() == [
        "Título: Mapa de España", "Descripción: Con los ríos", "Asignatura: Geografía",
        "Curso: 1.º ESO", "Tema: Relieve", "Etiquetas: ríos, mapas", "Autor: Marta",
        "Fecha: 12 de marzo", "Versión: 1", "Idioma: Castellano", "Tabla braille: Español",
        "Perfil de lector: intermedio", "Legibilidad: 84"]
    vacia = describir_entrada(_entrada(DatosEntrada("Repaso"), TipoEntrada.FICHA), HOY)
    assert "Es una ficha de ejercicios." in vacia
    assert "Legibilidad: sin gráficos que revisar" in vacia
    assert "Descripción" not in vacia


def test_recuento() -> None:
    assert contar_resultados(1, 5, 0) == "1 resultado."
    assert contar_resultados(12, 20, 2) == (
        "12 resultados. Hay 2 entradas que no se pueden leer.")
    assert contar_resultados(0, 5, 0).startswith("Ningún resultado.")
    assert "vacía" in contar_resultados(0, 0, 0)


def test_pregunta_antes_de_borrar() -> None:
    entrada = _entrada()
    assert "Atención" not in preguntar_borrado(entrada, "MARTA")
    assert "no la guardó usted, sino Marta" in preguntar_borrado(entrada, "Luis")
    assert "no dice quién" in preguntar_borrado(_entrada(DatosEntrada("Mapa")), "Luis")
    segunda = replace(entrada, version=2, anterior="00000000-0000-0000-0000-000000000002")
    assert "versiones anteriores" in preguntar_borrado(segunda, "Marta")


def test_acceso(almacen: Almacen) -> None:
    almacen.crear(DatosEntrada("Repaso"), FICHA)
    assert describir_acceso(almacen) == (
        "La carpeta se puede leer y escribir. Entradas, con las versiones anteriores: 1.")
    almacen.solo_lectura = True
    assert "solo lectura" in describir_acceso(almacen)
    with pytest.raises(ErrorBiblioteca, match="solo lectura"):
        almacen.exigir_escritura()


# Valores propuestos.
def test_propuesta_de_una_ficha() -> None:
    datos = proponer(Trabajo("Repaso", FICHA), Tabla.ESPANOL, "experto", "Marta")
    assert datos == DatosEntrada(
        "Repaso", asignatura="Matemáticas", curso="3.º ESO", autor="Marta", perfil="experto")


def test_propuesta_de_un_dibujo() -> None:
    tabla = tabla_de(FIGURA, Tabla.CATALAN)
    assert tabla is Tabla.GALLEGO
    datos = proponer(Trabajo("Figura: " + "a" * 200, FIGURA), tabla, "intermedio", "b" * 200)
    assert (datos.idioma, datos.tabla) == ("gl", Tabla.GALLEGO)
    assert (len(datos.titulo), len(datos.autor)) == (MAXIMOS["titulo"], MAXIMOS["autor"])


def test_propuesta_de_una_version_nueva() -> None:
    trabajo = Trabajo("otro", FIGURA, _entrada())
    datos = proponer(trabajo, Tabla.GALLEGO, "experto", "Luis")
    # Lo que ya se escribió se conserva; la legibilidad se vuelve a calcular.
    assert datos == replace(MAPA, tabla=Tabla.GALLEGO, autor="Luis", legibilidad=None)


def test_etiquetas_y_autor(monkeypatch: pytest.MonkeyPatch) -> None:
    assert separar_etiquetas(" ríos, mapa físico;; relieve ,") == ("ríos", "mapa físico", "relieve")
    monkeypatch.setenv("USERNAME", "docente")
    for variable in ("LOGNAME", "USER", "LNAME"):
        monkeypatch.delenv(variable, raising=False)
    assert (autor_de("Marta"), autor_de("")) == ("Marta", "docente")


def test_preferencias(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    configuracion = Configuracion(
        celdas_linea=20, biblioteca=OpcionesBiblioteca(r"\\centro\biblioteca", "Marta"))
    guardar_configuracion(configuracion, ruta)
    assert cargar_configuracion(ruta) == configuracion
    texto = ruta.read_text(encoding="utf-8")
    ruta.write_text(texto.replace('"biblioteca": {', '"antes": {'), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion()  # con un campo desconocido no vale


def test_configuracion_anterior_sin_biblioteca(tmp_path: Path) -> None:
    ruta = tmp_path / "configuracion.json"
    guardar_configuracion(Configuracion(celdas_linea=20), ruta)
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    del contenido["configuracion"]["biblioteca"]
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    assert cargar_configuracion(ruta) == Configuracion(celdas_linea=20)


# Búsqueda.
class _Receptor:
    """Recoge en el mismo hilo lo que llegaría a la ventana."""

    def __init__(self) -> None:
        self.resultados: list[Resultado] = []
        self.errores: list[Exception] = []
        self.llego = threading.Event()

    def terminar(self, resultado: Resultado) -> None:
        self.resultados.append(resultado)
        self.llego.set()

    def fallar(self, error: Exception) -> None:
        self.errores.append(error)
        self.llego.set()

    def esperar(self) -> Resultado:
        assert self.llego.wait(20)
        self.llego.clear()
        assert not self.errores
        return self.resultados[-1]


def _buscador(almacen: Almacen, receptor: _Receptor, **opciones: object) -> Buscador:
    return Buscador(
        almacen, receptor.terminar, receptor.fallar, lambda f, *a: f(*a), **opciones)


def _titulos(resultado: Resultado) -> list[str]:
    return [entrada.datos.titulo for entrada in resultado.entradas]


def test_retardo_solo_busca_lo_ultimo(
    almacen: Almacen, monkeypatch: pytest.MonkeyPatch
) -> None:
    almacen.crear(MAPA, FICHA)
    almacen.crear(DatosEntrada("Función"), FICHA)
    receptor = _Receptor()
    buscador = _buscador(almacen, receptor, espera=0.2)
    buscados = []
    hacer = buscador._buscar
    buscador._tarea._funcion = lambda texto, *resto: buscados.append(texto) or hacer(texto, *resto)
    for texto in ("m", "ma", "map"):  # se escribe más deprisa que el retardo
        buscador.pedir(texto, Filtros(), Orden.RELEVANCIA)
    resultado = receptor.esperar()
    assert buscados == ["map"]
    assert _titulos(resultado) == ["Mapa de España"]
    assert resultado.aviso == "1 resultado."
    assert resultado.valores["asignatura"] == ("Geografía",)  # las de todas, no solo las halladas
    buscador.pedir("x", Filtros(), Orden.RELEVANCIA)
    buscador.cancelar()
    assert not receptor.llego.wait(0.5)


def test_lee_la_carpeta_solo_cuando_se_pide(almacen: Almacen) -> None:
    receptor = _Receptor()
    buscador = _buscador(almacen, receptor, espera=0)
    buscador.pedir("", Filtros(), Orden.RELEVANCIA)
    assert "vacía" in receptor.esperar().aviso
    almacen.crear(MAPA, FICHA)
    buscador.pedir("", Filtros(), Orden.RELEVANCIA)
    assert receptor.esperar().entradas == ()
    buscador.pedir("", Filtros(), Orden.RELEVANCIA, leer_carpeta=True)
    assert _titulos(receptor.esperar()) == ["Mapa de España"]


def test_red_caida_y_papelera(almacen: Almacen) -> None:
    entrada = almacen.crear(MAPA, FICHA)
    vieja = almacen.crear(DatosEntrada("Vieja"), FICHA)
    almacen.borrar(vieja, datetime.now() - timedelta(days=40))
    receptor = _Receptor()
    buscador = _buscador(almacen, receptor, espera=0)
    buscador.pedir("mapa", Filtros(), Orden.RELEVANCIA)
    assert receptor.esperar().entradas == (entrada,)
    assert not list((almacen.carpeta / "_papelera").iterdir())
    almacen.carpeta.rename(almacen.carpeta.with_name("desconectada"))
    buscador.pedir("mapa", Filtros(), Orden.RELEVANCIA, leer_carpeta=True)
    resultado = receptor.esperar()
    assert resultado.entradas == (entrada,)
    assert "última lista leída" in resultado.aviso


def test_guardar_buscar_usar_y_exportar(almacen: Almacen, tmp_path: Path) -> None:
    """El recorrido de la etapa, sin ventana."""
    proyecto = almacen.crear(replace(MAPA, tabla=Tabla.GALLEGO), FIGURA)
    ficha = almacen.crear(DatosEntrada("Mapa mudo"), FICHA)
    receptor = _Receptor()
    buscador = _buscador(almacen, receptor, solo_proyectos=True, espera=0)
    buscador.pedir("mapa", Filtros(), Orden.RELEVANCIA)
    assert receptor.esperar().entradas == (proyecto,)
    material = almacen.material(proyecto)
    assert material.nombre == "Mapa de España.imabraille"
    assert componer(replace(FICHA, ejercicios=(Ejercicio("Sitúa los ríos.", material),)))
    with pytest.raises(ErrorBiblioteca, match="es una ficha"):
        almacen.material(ficha)
    exportar(almacen, [proyecto], tmp_path / "mapa.imabiblio")
    (tmp_path / "otra").mkdir()
    otra = Almacen(tmp_path / "otra")
    assert importar(otra, tmp_path / "mapa.imabiblio").importadas == (proyecto,)


def test_valores_de_los_filtros() -> None:
    entradas = [
        _entrada(), _entrada(replace(MAPA, asignatura="geografia", etiquetas=("Álgebra",))),
        _entrada(DatosEntrada("Otra", asignatura="Arte"))]
    assert valores(entradas) == {
        "asignatura": ("Arte", "Geografía"), "curso": ("1.º ESO",), "tema": ("Relieve",),
        "etiqueta": ("Álgebra", "mapas", "ríos")}
