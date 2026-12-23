"""Paquetes `.imabiblio`: llevar entradas a otra biblioteca, repetidas y archivos dañados."""

import json
import zipfile
from pathlib import Path

import pytest

from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.busqueda import buscar
from imabraille.nucleo.biblioteca.entrada import DatosEntrada, Entrada, ErrorBiblioteca
from imabraille.nucleo.biblioteca.indice import Indice
from imabraille.nucleo.biblioteca.paquetes import exportar, importar
from imabraille.nucleo.fichas.modelo import Cabecera, Ejercicio, Ficha
from imabraille.nucleo.pagina import Pagina

FICHA = Ficha(Cabecera("Repaso"), (Ejercicio("Suma."),), Pagina.desde_formato("A4"))


@pytest.fixture
def centros(tmp_path: Path) -> tuple[Almacen, Almacen]:
    for nombre in ("uno", "dos"):
        (tmp_path / nombre).mkdir()
    return Almacen(tmp_path / "uno"), Almacen(tmp_path / "dos")


@pytest.fixture
def entradas(centros: tuple[Almacen, Almacen]) -> list[Entrada]:
    return [centros[0].crear(DatosEntrada(t), FICHA) for t in ("Mapa", "Función", "Célula")]


def test_importar_salta_las_repetidas(
    centros: tuple[Almacen, Almacen], entradas: list[Entrada], tmp_path: Path
) -> None:
    origen, destino = centros
    exportar(origen, entradas[:1], tmp_path / "uno.imabiblio")
    assert importar(destino, tmp_path / "uno.imabiblio").repetidas == ()
    exportar(origen, entradas, tmp_path / "tres.imabiblio")
    hecha = importar(destino, tmp_path / "tres.imabiblio")
    assert (hecha.importadas, hecha.repetidas) == (tuple(entradas[1:]), (entradas[0],))
    assert str(hecha.resumen()) == (
        "2 entradas importadas. Ya estaban en la biblioteca y no se han cambiado: Mapa.")
    assert destino.ids() == {e.id for e in entradas}
    assert all(destino.abrir(e) == FICHA for e in entradas)
    assert destino.leer_miniatura(entradas[2]) == origen.leer_miniatura(entradas[2])
    indice = Indice(destino)
    indice.actualizar()
    assert buscar(indice, "celula") == [entradas[2]]


def test_version_nueva_en_otro_centro(
    centros: tuple[Almacen, Almacen], entradas: list[Entrada], tmp_path: Path
) -> None:
    origen, destino = centros
    segunda = origen.versionar(entradas[0], DatosEntrada("Mapa mudo"), FICHA)
    ruta = tmp_path / "p.imabiblio"
    exportar(origen, [segunda], ruta)
    importar(destino, ruta)  # sin la anterior
    exportar(origen, entradas[:1], ruta)
    importar(destino, ruta)
    indice = Indice(destino)
    indice.actualizar()
    assert buscar(indice, "mapa") == [segunda]


@pytest.mark.parametrize(("archivo", "contenido", "error"), [
    ("paquete.json", {"version": 99, "entradas": []}, "más nueva"),
    ("paquete.json", {"version": 1, "entradas": ["../fuera"]}, "no es un paquete"),
    ("paquete.json", [], "no es un paquete"),
    ("{id}/entrada.json", {"esquema": 1, "entrada": {}}, "está dañada"),
    ("{id}/ficha.imaficha", {}, "dañado"),
    ("{id}/miniatura.png", None, "no es un paquete"),
])
def test_paquete_danado(
    centros: tuple[Almacen, Almacen], entradas: list[Entrada], tmp_path: Path, archivo: str,
    contenido: object, error: str,
) -> None:
    bueno, malo = tmp_path / "bueno.imabiblio", tmp_path / "malo.imabiblio"
    exportar(centros[0], entradas, bueno)
    cambiado = archivo.format(id=entradas[2].id)
    with zipfile.ZipFile(bueno) as origen, zipfile.ZipFile(malo, "w") as destino:
        for nombre in origen.namelist():
            if nombre != cambiado:
                destino.writestr(nombre, origen.read(nombre))
            elif contenido is not None:
                destino.writestr(nombre, json.dumps(contenido))
    with pytest.raises(ErrorBiblioteca, match=error):
        importar(centros[1], malo)
    assert centros[1].ids() == set()  # todo o nada


def test_archivos_que_no_valen(centros: tuple[Almacen, Almacen], tmp_path: Path) -> None:
    ruta = tmp_path / "x.imabiblio"
    with pytest.raises(ErrorBiblioteca, match="No se puede leer"):
        importar(centros[1], ruta)
    ruta.write_bytes(b"nada")
    with pytest.raises(ErrorBiblioteca, match="no es un paquete"):
        importar(centros[1], ruta)
    with pytest.raises(ErrorBiblioteca, match="al menos una"):
        exportar(centros[0], [], ruta)
