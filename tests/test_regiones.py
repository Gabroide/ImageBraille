"""Regiones y texturas: detección, relleno, avisos, asignación, proceso, proyecto, textos y prueba."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from imabraille.__main__ import main
from imabraille.gui.panel_regiones import texto_region
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.prueba_tramas import prueba_tramas
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso, Resultado
from imabraille.nucleo.proyecto import EstadoProyecto, Proyecto, abrir_proyecto, guardar_proyecto
from imabraille.nucleo.regiones.modelo import EleccionRegion, Region, Trama
from imabraille.nucleo.regiones.tramas import (
    ORDEN_AUTOMATICO,
    asignar_tramas,
    crear_texturas,
    leyenda_tramas,
    patron,
)
from imabraille.nucleo.rotulos.leyenda import paginas_con_leyenda
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo
from imabraille.nucleo.trazado import ModoDeteccion

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)
NEGRO = (0, 0, 0)


def _cuadrado(x: int, y: int, ancho: int, alto: int) -> tuple[tuple[float, float], ...]:
    """Polígono con los vértices en puntos de la malla."""
    return tuple((2.0 * c, 2.0 * f) for c, f in (
        (x, y), (x + ancho, y), (x + ancho, y + alto), (x, y + alto)))


def _region(x: int, y: int, ancho: int, alto: int, trama: Trama | None = None, nombre: str = "") -> Region:
    return Region(f"{x}-{y}", _cuadrado(x, y, ancho, alto), nombre=nombre, trama=trama)


def _mapa() -> np.ndarray:
    """Rectángulo partido por una frontera, con un cuadrado dentro de la parte izquierda."""
    imagen = np.full((420, 600, 3), 255, np.uint8)
    cv2.rectangle(imagen, (40, 40), (560, 380), NEGRO, 5)
    cv2.line(imagen, (380, 40), (380, 380), NEGRO, 5)
    cv2.rectangle(imagen, (120, 120), (260, 260), NEGRO, 5)
    return imagen


def _ejecutar(proceso: Proceso, **filtro: object) -> Resultado:
    return proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro(**filtro))


def _distancia_minima(puntos: frozenset[tuple[int, int]], otros: np.ndarray) -> int:
    """Menor distancia, en puntos y contando la diagonal como 1."""
    a = np.array(sorted(puntos))
    return int(np.abs(a[:, None] - np.argwhere(otros)[None]).max(axis=2).min())


# Catálogo y relleno.
def test_patrones_del_catalogo() -> None:
    esperados = {
        Trama.DISPERSO: ["X...X...", "........", "........", "........", "..X...X."],
        Trama.DENSO: ["X.X.X.X.", "........", ".X.X.X.X", "........", "X.X.X.X."],
        Trama.HORIZONTAL: ["XXXXXXXX", "........", "........", "XXXXXXXX", "........"],
        Trama.VERTICAL: ["X..X..X."] * 5,
        Trama.DIAGONAL: ["X...X...", "...X...X", "..X...X.", ".X...X..", "X...X..."],
        Trama.CUADRICULA: ["XXXXXXXX", "X...X...", "X...X...", "X...X...", "XXXXXXXX"],
    }
    assert set(esperados) == set(Trama) == set(ORDEN_AUTOMATICO)
    for trama, filas in esperados.items():
        dibujo = ["".join("X" if p else "." for p in fila) for fila in patron(trama, 5, 8)]
        assert dibujo == filas, trama


@pytest.mark.parametrize("trama", list(Trama))
def test_margen_y_hueco(trama: Trama) -> None:
    region = Region("a", _cuadrado(5, 5, 50, 50), (_cuadrado(20, 20, 15, 15),), trama=trama)
    puntos = crear_texturas([region], MallaPuntos(PAGINA)).puntos
    esperados = set()
    for fila, columna in np.argwhere(patron(trama, PAGINA.filas, PAGINA.columnas)).tolist():
        # El contorno está en 5 y 55, y el hueco va de 20 a 35, incluidos.
        dentro = all(7 <= v <= 53 for v in (fila, columna))
        if dentro and not all(18 <= v <= 37 for v in (fila, columna)):
            esperados.add((fila, columna))
    # Sin líneas dibujadas, el borde del polígono todavía es región.
    assert puntos >= esperados
    assert not any(18 <= f <= 37 and 18 <= c <= 37 for f, c in puntos)


def test_la_trama_se_aparta_de_las_lineas_y_de_las_zonas_reservadas() -> None:
    malla = MallaPuntos(PAGINA).con_puntos((30, c) for c in range(5, 56))
    zonas = np.zeros_like(malla.matriz)
    zonas[40:43, 20:22] = True
    region = _region(5, 5, 50, 50, Trama.HORIZONTAL)
    puntos = crear_texturas([region], malla, zonas).puntos
    assert _distancia_minima(puntos, malla.matriz) == 3  # dos puntos vacíos entre medias
    assert _distancia_minima(puntos, zonas) == 3


# Avisos.
def test_aviso_de_vecinas_con_la_misma_trama() -> None:
    def avisos(separacion: int, otra: Trama) -> tuple[str, ...]:
        regiones = [
            _region(5, 5, 20, 20, Trama.VERTICAL), _region(25 + separacion, 5, 20, 20, otra)]
        return crear_texturas(regiones, MallaPuntos(PAGINA)).avisos

    esperado = ("Las regiones 1 y 2 son vecinas y llevan la misma trama, rayado vertical.",)
    assert avisos(0, Trama.VERTICAL) == avisos(3, Trama.VERTICAL) == esperado
    assert avisos(4, Trama.VERTICAL) == avisos(0, Trama.DENSO) == ()


def test_aviso_de_region_pequena() -> None:
    def texturas(lado: int, trama: Trama | None = Trama.DENSO):
        region = _region(10, 10, lado, lado, trama, "Andorra")
        contorno = [(f, c) for f in range(10, 11 + lado) for c in range(10, 11 + lado)
                    if f in (10, 10 + lado) or c in (10, 10 + lado)]
        return crear_texturas([region], MallaPuntos(PAGINA).con_puntos(contorno))

    # Contorno y margen quitan 6 puntos de los lado + 1 de cada fila.
    assert texturas(11).avisos == () and not texturas(11).pequenas
    assert texturas(10).avisos == (
        "La región 1, Andorra, es demasiado pequeña para que se note la trama.",)
    sin_trama = texturas(10, None)
    assert sin_trama.avisos == () and sin_trama.pequenas and not sin_trama.puntos


def test_aviso_de_mas_de_cinco_tramas() -> None:
    regiones = [_region(5 + 30 * (n % 3), 5 + 30 * (n // 3), 20, 20, t) for n, t in enumerate(Trama)]
    malla = MallaPuntos(PAGINA)
    assert crear_texturas(regiones[:5], malla).avisos == ()
    assert crear_texturas(regiones, malla).avisos == (
        "Hay 6 tramas distintas en la página. Con más de 5 cuesta reconocerlas.",)


# Asignación automática.
def test_asignacion_sin_repetir_en_vecinas_ni_pasar_de_cinco() -> None:
    regiones = [_region(2 + 12 * (n % 7), 5 + 12 * (n // 7), 12, 12) for n in range(21)]
    regiones[3] = replace(regiones[3], trama=Trama.DENSO)
    regiones.append(_region(5, 80, 5, 5))
    malla = MallaPuntos(PAGINA)
    nuevas = asignar_tramas(crear_texturas(regiones, malla))
    assert len(nuevas) == 20 and regiones[3].identificador not in nuevas
    assert nuevas[regiones[0].identificador] is ORDEN_AUTOMATICO[0]
    despues = [replace(r, trama=nuevas.get(r.identificador, r.trama)) for r in regiones]
    assert crear_texturas(despues, malla).avisos == ()


# Detección.
@pytest.mark.parametrize("modo", list(ModoDeteccion))
def test_regiones_con_frontera_comun_y_figura_dentro(modo: ModoDeteccion) -> None:
    proceso = Proceso(_mapa(), PAGINA)
    texturas = _ejecutar(proceso, modo=modo).texturas
    izquierda, derecha, dentro = texturas.regiones
    assert len(izquierda.huecos) == 1 and derecha.huecos == dentro.huecos == ()
    assert texturas.vecinas == ((1, 2), (0,), (0,))
    # En los modos de bordes, el contorno va por el lado del trazo y no por su centro.
    margen = 0.08 if modo is ModoDeteccion.TRAZOS else 0.16
    cm2 = (proceso.encaje.mm_por_px / 10) ** 2
    for region, pixeles in ((izquierda, 340 * 340 - 140 * 140), (derecha, 180 * 340), (dentro, 140 * 140)):
        assert region.area_cm2 == pytest.approx(pixeles * cm2, rel=margen)


def test_sin_frontera_hay_una_sola_region_y_abierta_ninguna() -> None:
    imagen = np.full((420, 600, 3), 255, np.uint8)
    cv2.polylines(imagen, [np.array([[60, 60], [500, 60], [500, 300], [60, 300]])], False, NEGRO, 5)
    assert _ejecutar(Proceso(imagen, PAGINA)).texturas.regiones == ()
    proceso = Proceso(_mapa(), PAGINA)
    detectadas = _ejecutar(proceso).detectadas
    # Al quitar el cuadrado interior desaparecen el hueco y su región.
    interior = next(x for x in detectadas if x.cerrada and max(p[0] for p in x.puntos) < 300)
    resultado = proceso.ejecutar(
        OpcionesPreproceso(), OpcionesFiltro(), {interior.identificador: False})
    assert [r.huecos for r in resultado.texturas.regiones] == [(), ()]


def test_nombre_automatico_y_del_usuario() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    proceso.poner_rotulos([
        Rotulo.crear("Francia", Rectangulo(430, 180, 80, 30)),
        Rotulo.crear("París", Rectangulo(430, 100, 60, 15)),
        Rotulo.crear("Mar", Rectangulo(2, 2, 30, 20))])
    regiones = _ejecutar(proceso).texturas.regiones
    assert [r.nombre for r in regiones] == ["", "Francia", ""]
    proceso.cambiar_region(regiones[1], nombre="Galia")
    assert _ejecutar(proceso).texturas.regiones[1].nombre == "Galia"
    proceso.cambiar_region(regiones[1], nombre="")
    assert proceso.elecciones == ()
    assert _ejecutar(proceso).texturas.regiones[1].nombre == "Francia"


def test_la_eleccion_se_mantiene_al_cambiar_filtros_y_papel() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    regiones = _ejecutar(proceso).texturas.regiones
    proceso.cambiar_region(regiones[0], trama=Trama.DIAGONAL)
    proceso.cambiar_region(regiones[2], nombre="Lago")
    otro_papel = proceso.con_pagina(Pagina.desde_formato("A3", distancia_mm=2.5))
    for caso, opciones in (
        (proceso, {"tolerancia_mm": 2.0}), (proceso, {"modo": ModoDeteccion.BORDES}), (otro_papel, {}),
    ):
        nuevas = _ejecutar(caso, **opciones).texturas.regiones
        assert [r.trama for r in nuevas] == [Trama.DIAGONAL, None, None]
        assert [r.nombre for r in nuevas] == ["", "", "Lago"]
        assert nuevas[0].identificador == regiones[0].identificador
    # Sin líneas no hay regiones, pero la elección no se pierde.
    assert _ejecutar(proceso, longitud_min_mm=5000.0).texturas.regiones == ()
    assert _ejecutar(proceso).texturas.regiones[0].trama is Trama.DIAGONAL


# Proceso completo.
def test_el_hueco_no_se_rellena_y_se_respeta_el_margen() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    lineas = _ejecutar(proceso)
    assert not lineas.texturas.puntos
    proceso.cambiar_region(lineas.texturas.regiones[0], trama=Trama.DENSO)
    resultado = _ejecutar(proceso)
    puntos = resultado.texturas.puntos
    assert puntos and resultado.malla.contar() == lineas.malla.contar() + len(puntos)
    assert _distancia_minima(puntos, lineas.malla.matriz) >= 3
    malla = MallaPuntos(PAGINA)
    f0, c0 = malla.mm_a_punto(*proceso.encaje.a_mm(120, 120))
    f1, c1 = malla.mm_a_punto(*proceso.encaje.a_mm(260, 260))
    assert not any(f0 <= f <= f1 and c0 <= c <= c1 for f, c in puntos)


def test_un_punto_borrado_sigue_borrado_al_cambiar_la_trama() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    region = _ejecutar(proceso).texturas.regiones[0]
    proceso.cambiar_region(region, trama=Trama.HORIZONTAL)
    antes = _ejecutar(proceso).texturas.puntos
    cuadricula = patron(Trama.CUADRICULA, PAGINA.filas, PAGINA.columnas)
    punto = next(p for p in sorted(antes) if cuadricula[p])
    proceso.edicion.borrar(*punto)
    assert not _ejecutar(proceso).malla.tiene(*punto)
    proceso.cambiar_region(region, trama=Trama.CUADRICULA)
    resultado = _ejecutar(proceso)
    assert punto in resultado.texturas.puntos and resultado.conversion.malla.tiene(*punto)
    assert not resultado.malla.tiene(*punto)


def test_borrar_aislados_no_borra_la_trama() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    proceso.cambiar_region(_ejecutar(proceso).texturas.regiones[1], trama=Trama.DISPERSO)
    resultado = _ejecutar(proceso)
    proceso.edicion.borrar_aislados(resultado.conversion.malla, resultado.texturas.puntos)
    assert not proceso.edicion.borrados & resultado.texturas.puntos


def test_la_clave_cabe_dentro_de_una_region_con_trama() -> None:
    pagina = Pagina.desde_formato("A4", distancia_mm=2.5)
    proceso = Proceso(_mapa(), pagina)
    proceso.poner_rotulos([Rotulo.crear("Francia", Rectangulo(430, 180, 80, 30))])
    sin_trama = _ejecutar(proceso)
    proceso.cambiar_region(sin_trama.texturas.regiones[1], trama=Trama.CUADRICULA)
    con_trama = _ejecutar(proceso)
    assert con_trama.avisos_claves == ()
    assert con_trama.malla.contar() == sin_trama.malla.contar() + len(con_trama.texturas.puntos)
    # La clave es «a», un solo punto: lejos de él y del resto de su celda no hay trama.
    assert _distancia_minima(con_trama.texturas.puntos, sin_trama.malla.matriz) >= 3


# Proyecto.
def _estado(**campos: object) -> EstadoProyecto:
    return EstadoProyecto(
        "mapa.png", PAGINA, OpcionesPreproceso(), OpcionesFiltro(), {}, frozenset(), frozenset(), **campos)


def test_proyecto_con_regiones_es_version_6(tmp_path: Path) -> None:
    proceso = Proceso(_mapa(), PAGINA)
    regiones = _ejecutar(proceso).texturas.regiones
    proceso.cambiar_region(regiones[0], trama=Trama.CUADRICULA, nombre="España")
    proceso.cambiar_region(regiones[1], nombre="Francia")
    proyecto = Proyecto(
        cv2.imencode(".png", _mapa())[1].tobytes(), _estado(regiones=proceso.elecciones))
    ruta = tmp_path / "p.imabraille"
    guardar_proyecto(proyecto, ruta)
    with zipfile.ZipFile(ruta) as archivo:
        assert json.loads(archivo.read("proyecto.json"))["version"] == 6
    abierto = abrir_proyecto(ruta)
    assert abierto == proyecto
    nuevas = _ejecutar(abierto.crear_proceso()).texturas.regiones
    assert [(r.nombre, r.trama) for r in nuevas] == [
        ("España", Trama.CUADRICULA), ("Francia", None), ("", None)]


@pytest.mark.parametrize(("rotulos", "version"), [
    ((), 1), ((Rotulo.crear("Mar", Rectangulo(1, 1, 9, 9)),), 5)])
def test_proyectos_anteriores(tmp_path: Path, rotulos: tuple[Rotulo, ...], version: int) -> None:
    ruta = tmp_path / "p.imabraille"
    proyecto = Proyecto(b"imagen", _estado(rotulos=rotulos))
    guardar_proyecto(proyecto, ruta)
    with zipfile.ZipFile(ruta) as archivo:
        contenido = json.loads(archivo.read("proyecto.json"))
    assert contenido["version"] == version and "regiones" not in contenido["estado"]
    assert abrir_proyecto(ruta) == proyecto


def test_eleccion_vacia_se_quita() -> None:
    proceso = Proceso(_mapa(), PAGINA)
    region = _ejecutar(proceso).texturas.regiones[2]
    proceso.cambiar_region(region, trama=Trama.DENSO)
    (eleccion,) = proceso.elecciones
    assert isinstance(eleccion, EleccionRegion)
    assert 120 < eleccion.x < 260 and 120 < eleccion.y < 260
    proceso.cambiar_region(region, trama=None)
    assert proceso.elecciones == ()


# Leyenda y textos.
def test_leyenda_de_tramas() -> None:
    regiones = [
        _region(5, 5, 20, 20, Trama.HORIZONTAL, "Francia"), _region(5, 30, 20, 20, Trama.DENSO),
        _region(40, 5, 20, 20, Trama.HORIZONTAL, "Italia"), _region(40, 30, 20, 20, None, "Mar"),
        _region(40, 60, 20, 20, Trama.HORIZONTAL)]
    frases = [
        "Rayado horizontal: Francia, Italia y 1 región sin nombre",
        "Punteado denso: 1 región sin nombre"]
    assert leyenda_tramas(regiones) == frases
    texto, _ = paginas_con_leyenda(MallaPuntos(PAGINA), [], "Leyenda de mapa", regiones=regiones)
    leido = " ".join(
        Traductor().a_texto(linea, Tabla.ESPANOL).strip() for linea in texto.lineas if linea)
    assert leido == " ".join(["Leyenda de mapa", *frases])


def test_texto_de_la_lista() -> None:
    regiones = [
        _region(5, 5, 30, 30, Trama.HORIZONTAL, "Francia"), _region(35, 5, 30, 30),
        _region(5, 35, 5, 5)]
    texturas = crear_texturas(regiones, MallaPuntos(PAGINA))
    assert [texto_region(texturas, n) for n in range(3)] == [
        "Región 1: Francia, rayado horizontal, 36 cm², vecina de 2 y 3",
        "Región 2: sin nombre, sin trama, 36 cm², vecina de 1",
        "Región 3: sin nombre, sin trama, 1,0 cm², vecina de 1, pequeña para una trama"]


# Prueba física.
@pytest.mark.parametrize("papel", ["A4", "A3"])
def test_cli_prueba_tramas(tmp_path: Path, papel: str) -> None:
    salida = tmp_path / "tramas.ibe"
    assert main(["prueba-tramas", "--papel", papel, "--salida", str(salida)]) == 0
    pagina = Pagina.desde_formato(papel)
    malla = decodificar(salida.read_bytes()).a_malla(pagina)
    assert np.array_equal(malla.matriz, prueba_tramas(pagina).matriz)
    # Primer cuadrado: contorno de 16 puntos de lado, sin las esquinas, y su trama tras el margen.
    assert malla.matriz[5, 6:20].all() and malla.matriz[6:20, 20].all()
    libre = slice(8, 18)
    for n, trama in enumerate(Trama):
        # Cada 45 mm hay un cuadrado: 22,5 puntos, que se redondean.
        f, c = (round(45 * v / 2 + 0.01) for v in (n // 3, n % 3))
        zona = slice(libre.start + f, libre.stop + f), slice(libre.start + c, libre.stop + c)
        esperada = patron(trama, malla.filas, malla.columnas)[zona]
        assert np.array_equal(malla.matriz[zona], esperada), trama
