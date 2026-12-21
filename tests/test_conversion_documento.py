"""Documento con imágenes: páginas, orden, avisos, filas del panel, tramos y proyecto v2."""

import json
import zipfile
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from docx import Document as DocumentoWord

from imabraille.__main__ import main
from imabraille.gui.dialogo_imprimir import canales_de_trabajos
from imabraille.gui.resumen_impresion import texto_resumen
from imabraille.gui.panel_documento import filas_documento
from imabraille.impresion.canales import CanalArchivo, CanalTCP
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import FORMATOS_IMAGEN, Formato, exportar
from imabraille.impresion.index_v5 import generar_trabajos
from imabraille.nucleo import conversion_documento
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import lineas_a_texto
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.conversion_documento import ConversorDocumento, EstadoDocumento
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica, PaginaTexto
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.lectura.modelo import (
    Documento,
    Elemento_lista,
    Imagen,
    Parrafo,
    Titulo,
)
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import (
    ProyectoDocumento,
    ProyectoNoValido,
    abrir_proyecto,
    guardar_proyecto,
)

PAGINA = Pagina.desde_formato("A4")


def _png(fila: int | None) -> bytes:
    imagen = np.full((120, 160, 3), 255, np.uint8)
    if fila is not None:
        imagen[fila:fila + 3, 20:140] = 0
    return cv2.imencode(".png", imagen)[1].tobytes()


def _documento() -> Documento:
    return Documento("Ríos", [
        Titulo(1, "El río"),
        Parrafo("Antes."),
        Imagen(_png(60), "Mapa del río"),
        Elemento_lista(2, "Entre las dos."),
        Imagen(_png(30)),
        Parrafo("Final."),
    ], ["Aviso del lector."])


def _estado(documento: Documento, *omitidas: int) -> EstadoDocumento:
    estado = EstadoDocumento.inicial(documento, "ríos ñ.docx", PAGINA)
    for indice in omitidas:
        estado = estado.con_imagen(indice, replace(estado.imagenes[indice], incluida=False))
    return estado


def _tipos(paginas: tuple[PaginaBraille, ...]) -> list[type]:
    return [type(hoja) for hoja in paginas]


def _texto(hoja: PaginaBraille) -> str:
    return lineas_a_texto(hoja.lineas, Tabla.ESPANOL).lower()


def test_una_imagen_omitida() -> None:
    documento = _documento()
    resultado = ConversorDocumento(documento).convertir(_estado(documento, 1))
    assert _tipos(resultado.paginas) == [PaginaTexto, PaginaGrafica, PaginaTexto]
    assert _texto(resultado.paginas[0]).rstrip().endswith("figura 1. mapa del río")
    assert "entre las dos" in _texto(resultado.paginas[2])
    assert "final" in _texto(resultado.paginas[2])
    assert "figura" not in _texto(resultado.paginas[2])
    assert resultado.omitidas == 1
    assert resultado.avisos == ("Aviso del lector.",)
    assert resultado.resumen().startswith(
        "Páginas de texto: 2. Páginas gráficas: 1. Imágenes omitidas: 1. Avisos: 1.")


def test_las_figuras_se_numeran_sin_las_omitidas() -> None:
    documento = _documento()
    resultado = ConversorDocumento(documento).convertir(_estado(documento, 0))
    assert _tipos(resultado.paginas) == [PaginaTexto, PaginaGrafica, PaginaTexto]
    assert "figura 1" in _texto(resultado.paginas[0])
    assert "Imagen 2: no tiene texto alternativo." in resultado.avisos


def test_todo_incluido_en_orden() -> None:
    documento = _documento()
    resultado = ConversorDocumento(documento).convertir(_estado(documento))
    assert _tipos(resultado.paginas) == [
        PaginaTexto, PaginaGrafica, PaginaTexto, PaginaGrafica, PaginaTexto]
    primera, segunda = resultado.paginas[1].malla.matriz, resultado.paginas[3].malla.matriz
    assert np.nonzero(primera)[0].mean() > np.nonzero(segunda)[0].mean()


def test_imagen_sin_puntos_avisa() -> None:
    documento = Documento("x", [Imagen(_png(None), "Nada")])
    resultado = ConversorDocumento(documento).convertir(_estado(documento))
    assert any("ningún punto" in aviso for aviso in resultado.avisos)


def test_documento_vacio() -> None:
    documento = Documento("x")
    assert ConversorDocumento(documento).convertir(_estado(documento)).paginas == ()


def test_edicion_propia_y_calculo_en_memoria(monkeypatch: pytest.MonkeyPatch) -> None:
    documento = _documento()
    conversor, estado = ConversorDocumento(documento), _estado(documento)
    assert conversor.puntos(0, estado) is None
    conversor.convertir(estado)
    antes = conversor.puntos(0, estado), conversor.puntos(1, estado)
    calculos = []
    original = conversion_documento.decodificar_imagen
    monkeypatch.setattr(
        conversion_documento, "decodificar_imagen",
        lambda datos, nombre: calculos.append(nombre) or original(datos, nombre))
    editado = estado.con_imagen(0, replace(estado.imagenes[0], anadidos=frozenset({(0, 0)})))
    assert conversor.puntos(0, editado) is None
    resultado = conversor.convertir(editado)
    assert calculos == ["imagen 1"]
    assert resultado.paginas[1].malla.tiene(0, 0)
    assert (conversor.puntos(0, editado), conversor.puntos(1, editado)) == (antes[0] + 1, antes[1])


def test_el_preajuste_no_cambia_las_imagenes_tocadas() -> None:
    estado = _estado(_documento(), 1)
    mapa = PREAJUSTES["Mapa"]
    estado = estado.con_imagen(
        0, replace(estado.imagenes[0], preproceso=mapa.preproceso, filtro=mapa.filtro))
    nuevo = estado.con_preajuste("Diagrama o esquema")
    assert [a.preajuste for a in nuevo.imagenes] == ["Mapa", "Diagrama o esquema"]
    assert not nuevo.imagenes[1].incluida


def test_cambiar_el_papel_quita_los_puntos_editados() -> None:
    estado = _estado(_documento())
    estado = estado.con_imagen(
        0, replace(estado.imagenes[0], manuales={"a": True}, borrados=frozenset({(1, 1)})))
    nuevo = estado.con_pagina(Pagina.desde_formato("A3"))
    assert not nuevo.imagenes[0].editada
    assert nuevo.imagenes[0].manuales == {"a": True}


def test_filas_del_panel() -> None:
    documento = _documento()
    estado = _estado(documento, 1).con_preajuste("Diagrama o esquema")
    filas = filas_documento(documento, estado, lambda _i: 1240)
    assert [indice for _, indice in filas] == [None, None, 0, None, 1, None]
    assert filas[0][0] == "Título de nivel 1: El río"
    assert filas[2][0].startswith("Imagen 1, incluida, preajuste Diagrama o esquema, 1240 puntos")
    assert filas[3][0] == "Lista, nivel 2: Entre las dos."
    assert filas[4][0] == "Imagen 2, omitida, sin texto alternativo"


def test_trabajos_por_tramos_en_orden() -> None:
    documento = _documento()
    paginas = ConversorDocumento(documento).convertir(_estado(documento, 1)).paginas
    reparto = repartir([paginas], False)
    trabajos = generar_trabajos(reparto, PAGINA, copias=2)
    assert len(trabajos) == 6 and trabajos[:3] == trabajos[3:]
    leidos = [decodificar(datos) for datos in trabajos[:3]]
    assert [t.copias for t in leidos] == [1, 1, 1]
    assert [_tipos(t.paginas)[0] is PaginaTexto for t in leidos] == [True, False, True]
    assert "Trabajos: 3." in texto_resumen(reparto, PAGINA, [])
    solo_texto = generar_trabajos(repartir([paginas[:1]], False), PAGINA, copias=2)
    assert len(solo_texto) == 1 and decodificar(solo_texto[0]).copias == 2


def test_un_archivo_por_trabajo(tmp_path: Path) -> None:
    canales = canales_de_trabajos(CanalArchivo(tmp_path / "v1.prn"), 10)
    assert [c.ruta.name for c in canales][::9] == ["v1-01.prn", "v1-10.prn"]
    unico, red = CanalArchivo(tmp_path / "v1.prn"), CanalTCP("equipo", 9100)
    assert canales_de_trabajos(unico, 1) == [unico]
    assert canales_de_trabajos(red, 2) == [red, red]


@pytest.mark.parametrize("formato", FORMATOS_IMAGEN)
def test_exportar_documento(formato: Formato) -> None:
    documento = _documento()
    paginas = ConversorDocumento(documento).convertir(_estado(documento, 1)).paginas
    datos = exportar(paginas, PAGINA, formato)
    if formato is Formato.IBE:
        assert len(decodificar(datos).paginas) == 3
    else:
        assert datos.count(b"\f") == 2


# Proyecto, versión 2.
def _proyecto() -> ProyectoDocumento:
    documento = _documento()
    estado = replace(_estado(documento, 1), tabla=Tabla.CATALAN)
    estado = estado.con_imagen(0, replace(
        estado.imagenes[0], manuales={"a": False}, borrados=frozenset({(3, 4)}),
        anadidos=frozenset({(0, 0)})))
    return ProyectoDocumento(b"archivo original", documento, estado)


def test_proyecto_ida_y_vuelta(tmp_path: Path) -> None:
    ruta = tmp_path / "d.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    vuelta = abrir_proyecto(ruta)
    assert vuelta == _proyecto()
    with zipfile.ZipFile(ruta) as archivo:
        assert json.loads(archivo.read("proyecto.json"))["version"] == 2
        assert archivo.read("documento") == b"archivo original"


@pytest.mark.parametrize("cambio", ["sin_imagen", "imagenes", "tabla", "bloque", "punto"])
def test_proyecto_no_valido(tmp_path: Path, cambio: str) -> None:
    ruta = tmp_path / "d.imabraille"
    guardar_proyecto(_proyecto(), ruta)
    with zipfile.ZipFile(ruta) as archivo:
        entradas = {nombre: archivo.read(nombre) for nombre in archivo.namelist()}
    contenido = json.loads(entradas["proyecto.json"])
    if cambio == "sin_imagen":
        del entradas["imagenes/2"]
    elif cambio == "imagenes":
        contenido["estado"]["imagenes"].pop()
    elif cambio == "tabla":
        contenido["estado"]["tabla"] = "OTRA"
    elif cambio == "bloque":
        contenido["contenido"]["bloques"][0]["tipo"] = "otro"
    else:
        contenido["estado"]["imagenes"][0]["anadidos"] = [[100000, 0]]
    entradas["proyecto.json"] = json.dumps(contenido).encode()
    with zipfile.ZipFile(ruta, "w") as archivo:
        for nombre, datos in entradas.items():
            archivo.writestr(nombre, datos)
    with pytest.raises(ProyectoNoValido):
        abrir_proyecto(ruta)


def _docx(ruta: Path) -> Path:
    word = DocumentoWord()
    word.add_heading("El río", 1)
    word.add_paragraph("Antes.")
    word.add_picture(BytesIO(_png(60)))
    word.add_paragraph("Final.")
    word.save(ruta)
    return ruta


def test_cli_convierte_un_docx_con_imagen(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    origen, salida = str(_docx(tmp_path / "ríos ñ.docx")), tmp_path / "ríos.ibe"
    assert main(["convertir", origen, "--salida", str(salida)]) == 0
    paginas = decodificar(salida.read_bytes()).a_paginas(PAGINA)
    assert _tipos(paginas) == [PaginaTexto, PaginaGrafica, PaginaTexto]
    assert _texto(paginas[0]).startswith("el río")
    assert paginas[1].malla.contar() > 10
    assert "Páginas gráficas: 1" in capsys.readouterr().out


def test_cli_documento_formato_y_tabla(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    origen = str(_docx(tmp_path / "a.docx"))
    contraido = ["convertir", origen, "--tabla", "contraido", "--salida"]
    assert main([*contraido, str(tmp_path / "b.brf")]) == 0
    assert main(["convertir", origen, "--salida", str(tmp_path / "a.brf")]) == 0
    assert (tmp_path / "a.brf").read_bytes() != (tmp_path / "b.brf").read_bytes()
    assert main(["convertir", origen, "--salida", str(tmp_path / "sin")]) == 0
    assert (tmp_path / "sin.ibe").is_file()
    assert main([*contraido, str(tmp_path / "c.ibe"), "--vista"]) == 2
    assert "--vista" in capsys.readouterr().err
