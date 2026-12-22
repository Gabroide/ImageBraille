"""Revisión de legibilidad: reglas con mallas sintéticas, puntuación, acciones y origen."""

import math
from collections.abc import Iterable
from dataclasses import replace
from time import perf_counter

import numpy as np
import pytest

from imabraille.i18n import contenido
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.estadistica.datos import leer_texto
from imabraille.nucleo.estadistica.graficos import OpcionesGrafico, TipoGrafico, dibujar_grafico
from imabraille.nucleo.estadistica.informe import componer_grafico
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica, terminar
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.legibilidad.acciones import Ajustes, Aplicador, TipoAccion
from imabraille.nucleo.legibilidad.origen import Clase, MapaOrigen, Panel, Registro
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.reglas import (
    Hallazgo, Severidad, Zona, angulo, bordes, carga, claves, densidad, fragmentos, pendientes,
    pequenos, separacion, tramas,
)
from imabraille.nucleo.legibilidad.revision import Revision, revisar
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.regiones.modelo import Region
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO, crear_texturas
from imabraille.nucleo.rotulos.modelo import Origen, Rectangulo, Rotulo

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.0)
PRINCIPIANTE, INTERMEDIO, EXPERTO = (
    PERFILES[n] for n in ("principiante", "intermedio", "experto"))
Punto = tuple[int, int]


def hoja(*lineas: Iterable[Punto], borrable: bool = True) -> PaginaGrafica:
    """Página con una línea por recorrido, como si saliera de una imagen."""
    registro = Registro(filtrable=borrable)
    malla = MallaPuntos(PAGINA)
    for numero, camino in enumerate(map(list, lineas), 1):
        malla = malla.con_puntos(camino)
        registro.linea(f"l{numero}", f"la línea {numero}", camino, borrable=borrable)
    return PaginaGrafica(malla, origen=registro.mapa(malla))


def aplicar(regla, pagina: PaginaGrafica, perfil) -> list[Hallazgo]:
    return regla(pagina.malla, pagina.origen.vigente(pagina.malla), perfil)


def suelta(*puntos: Punto) -> PaginaGrafica:
    return PaginaGrafica(MallaPuntos(PAGINA).con_puntos(puntos))


def test_perfiles_de_la_referencia() -> None:
    assert [p.densidad_max for p in PERFILES.values()] == [45, 55, 65]
    assert [p.separacion_min for p in PERFILES.values()] == [3, 2, 2]
    assert [p.elementos_max for p in PERFILES.values()] == [15, 30, 50]


def test_pagina_limpia_y_pagina_de_texto() -> None:
    assert revisar(hoja(segmento((20, 20), (20, 60))), PRINCIPIANTE) == Revision()
    assert revisar(PaginaTexto(((1, 2),)), PRINCIPIANTE).puntuacion == 100
    assert revisar(PaginaGrafica(MallaPuntos(PAGINA)), PRINCIPIANTE).hallazgos == ()


def test_zona_saturada() -> None:
    pagina = suelta(*((f, c) for f in range(40, 52) for c in range(20, 32)))
    hallazgo, = aplicar(densidad, pagina, EXPERTO)
    assert hallazgo.severidad is Severidad.ERROR
    z = hallazgo.zona
    assert z.fila0 <= 40 and z.columna0 <= 20 and z.fila1 >= 51 and z.columna1 >= 31
    assert hallazgo.accion.tipo is TipoAccion.ESCALAR
    # Con filtros, se propone simplificar.
    de_imagen = replace(pagina, origen=MapaOrigen(filtrable=True))
    assert aplicar(densidad, de_imagen, EXPERTO)[0].accion.tipo is TipoAccion.SIMPLIFICAR


def test_densidad_segun_el_perfil() -> None:
    # Filas alternas: el 50 % de cada ventana.
    pagina = suelta(*((f, c) for f in range(40, 60, 2) for c in range(20, 40)))
    assert len(aplicar(densidad, pagina, PRINCIPIANTE)) == 1
    assert aplicar(densidad, pagina, INTERMEDIO) == []


@pytest.mark.parametrize("vacios, principiante, experto", [(1, 1, 1), (2, 1, 0), (3, 0, 0)])
def test_separacion(vacios: int, principiante: int, experto: int) -> None:
    pagina = hoja(
        segmento((30, 20), (30, 60)), segmento((31 + vacios, 20), (31 + vacios, 50)))
    hallados = aplicar(separacion, pagina, PRINCIPIANTE)
    assert len(hallados) == principiante
    assert len(aplicar(separacion, pagina, EXPERTO)) == experto
    for hallazgo in hallados:
        assert hallazgo.severidad is Severidad.ERROR
        # Se borra la más corta.
        assert hallazgo.accion.tipo is TipoAccion.BORRAR
        assert len(hallazgo.accion.puntos) == 31


def test_lineas_pegadas_y_lineas_que_se_cruzan() -> None:
    pegadas = hoja(segmento((30, 20), (30, 60)), segmento((31, 20), (31, 60)))
    assert len(aplicar(separacion, pegadas, EXPERTO)) == 1
    cruz = hoja(segmento((30, 20), (30, 60)), segmento((10, 40), (50, 40)))
    assert aplicar(separacion, cruz, PRINCIPIANTE) == []
    # El mismo lado en dos figuras se dibuja una vez.
    comun = hoja(segmento((30, 20), (30, 60)), segmento((30, 20), (30, 60)))
    assert aplicar(separacion, comun, PRINCIPIANTE) == []


def test_una_linea_calculada_no_se_propone_borrar() -> None:
    pagina = hoja(segmento((30, 20), (30, 60)), segmento((32, 20), (32, 60)), borrable=False)
    assert aplicar(separacion, pagina, EXPERTO)[0].accion.tipo is TipoAccion.ESCALAR


def test_una_linea_que_vuelve_no_confunde_el_angulo() -> None:
    # La vertical se cruza a 90 grados y, 10 puntos después, da la vuelta.
    codo = [*segmento((20, 40), (40, 40)), *segmento((40, 40), (40, 43)),
            *segmento((40, 43), (20, 43))]
    assert aplicar(angulo, hoja(segmento((30, 10), (30, 41)), codo), EXPERTO) == []


def _en_angulo(grados: float) -> PaginaGrafica:
    fin = 60 - round(55 * math.sin(math.radians(grados))), 10 + round(
        55 * math.cos(math.radians(grados)))
    return hoja(segmento((60, 10), (60, 65)), segmento((60, 10), fin))


@pytest.mark.parametrize("grados, principiante, experto", [(10, 1, 1), (22, 1, 0), (45, 0, 0)])
def test_angulo(grados: int, principiante: int, experto: int) -> None:
    pagina = _en_angulo(grados)
    hallados = aplicar(angulo, pagina, PRINCIPIANTE)
    assert len(hallados) == principiante
    assert len(aplicar(angulo, pagina, EXPERTO)) == experto
    for hallazgo in hallados:
        assert hallazgo.severidad is Severidad.AVISO
        assert hallazgo.zona.fila1 == 60 and hallazgo.zona.columna0 == 10


def test_lineas_seguidas_no_forman_angulo_agudo() -> None:
    pagina = hoja(segmento((60, 10), (60, 40)), segmento((60, 40), (60, 70)))
    assert aplicar(angulo, pagina, PRINCIPIANTE) == []


def test_fragmentos_y_deshacer_en_un_paso() -> None:
    pagina = hoja(segmento((20, 20), (20, 60)))
    sueltos = {(50, 20), (60, 40), (70, 60)}
    malla = pagina.malla.con_puntos(sueltos)
    revision = revisar(replace(pagina, malla=malla), PRINCIPIANTE)
    hallazgo, = revision.hallazgos
    assert hallazgo.severidad is Severidad.SUGERENCIA and revision.puntuacion == 99
    assert hallazgo.zona == Zona(50, 20, 50, 20)
    assert hallazgo.mensaje == "3 fragmentos de 1 o 2 puntos"
    edicion = CapaEdicion()
    aplicador = Aplicador(edicion, Ajustes())
    assert aplicador.aplicar(hallazgo.accion)
    assert edicion.aplicar(malla).contar() == pagina.malla.contar()
    assert not aplicador.aplicar(hallazgo.accion)  # ya están borrados
    assert aplicador.deshacer()
    assert edicion.aplicar(malla).contar() == malla.contar() and not edicion.puede_deshacer
    assert not aplicador.deshacer()


def test_una_linea_discontinua_no_son_fragmentos() -> None:
    camino = segmento((30, 20), (30, 60))
    registro = Registro()
    registro.linea("l", "la curva", camino)
    malla = MallaPuntos(PAGINA).con_puntos(camino[::4])
    pagina = PaginaGrafica(malla, origen=registro.mapa(malla))
    assert revisar(pagina, PRINCIPIANTE).hallazgos == ()
    assert len(aplicar(fragmentos, PaginaGrafica(malla), PRINCIPIANTE)) == 1


def test_elemento_pequeno_segun_el_perfil() -> None:
    pagina = hoja(segmento((30, 30), (30, 33)))  # 6 mm
    hallazgo, = aplicar(pequenos, pagina, PRINCIPIANTE)
    assert hallazgo.severidad is Severidad.AVISO
    assert hallazgo.accion.tipo is TipoAccion.BORRAR
    assert aplicar(pequenos, pagina, INTERMEDIO) == []
    calculado = hoja(segmento((30, 30), (30, 33)), borrable=False)
    assert aplicar(pequenos, calculado, PRINCIPIANTE)[0].accion.factor == pytest.approx(8 / 6)


def _seis_tramas(filtrable: bool) -> PaginaGrafica:
    lado = 30.0
    regiones = []
    for i, trama in enumerate(ORDEN_AUTOMATICO):
        x, y = 10 + 50 * (i % 3), 10 + 50 * (i // 3)
        regiones.append(Region(
            f"r{i}", ((x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado)), trama=trama))
    malla = MallaPuntos(PAGINA)
    texturas = crear_texturas(regiones, malla)
    malla = malla.con_puntos(texturas.puntos)
    registro = Registro(filtrable=filtrable)
    registro.tramas(texturas, malla)
    return PaginaGrafica(malla, origen=registro.mapa(malla))


def test_seis_tramas() -> None:
    pagina = _seis_tramas(True)
    hallazgo, = aplicar(tramas, pagina, EXPERTO)
    assert hallazgo.severidad is Severidad.AVISO
    # El aviso del dibujo sobre lo mismo no se repite como pendiente.
    assert aplicar(pendientes, pagina, EXPERTO) == []
    aplicador = Aplicador(CapaEdicion(), Ajustes())
    assert aplicador.aplicar(aplicar(tramas, pagina, PRINCIPIANTE)[0].accion)
    nuevas = dict(aplicador.ajustes.tramas)
    finales = {
        nuevas.get(r.identificador, r.trama) for r in pagina.origen.texturas.regiones}
    assert len(nuevas) == 3 and len(finales) == 3
    assert aplicador.deshacer() and aplicador.ajustes == Ajustes()
    calculada = aplicar(tramas, _seis_tramas(False), EXPERTO)[0].accion
    assert (calculada.tipo, calculada.panel) == (TipoAccion.ABRIR, Panel.REGIONES)


def test_punto_en_el_borde() -> None:
    hallazgo, = aplicar(bordes, suelta((0, 30)), EXPERTO)
    assert hallazgo.severidad is Severidad.ERROR and hallazgo.zona == Zona(0, 30, 0, 30)
    aplicador = Aplicador(CapaEdicion(), Ajustes())
    assert aplicador.aplicar(hallazgo.accion) and aplicador.ajustes.escala == 0.98
    assert aplicar(bordes, suelta((1, 30)), EXPERTO) == []


def test_los_ejes_pueden_llegar_al_borde() -> None:
    eje, curva = segmento((0, 40), (60, 40)), segmento((0, 60), (30, 60))
    registro = Registro()
    registro.ejes({"el eje y": eje})
    malla = MallaPuntos(PAGINA).con_puntos([*eje, (1, 39), (1, 41)])
    pagina = PaginaGrafica(malla, origen=registro.mapa(malla))
    assert aplicar(bordes, pagina, EXPERTO) == []
    # Una curva en el mismo borde sí cuenta, y solo ella.
    registro.linea("curva", "la curva", curva)
    malla = malla.con_puntos(curva)
    hallazgo, = aplicar(
        bordes, PaginaGrafica(malla, origen=registro.mapa(malla)), EXPERTO)
    assert hallazgo.zona == Zona(0, 60, 0, 60)


def test_carga_y_simplificar() -> None:
    pagina = hoja(*(segmento((5 + 7 * i, 10), (5 + 7 * i, 60)) for i in range(16)))
    hallazgo, = revisar(pagina, PRINCIPIANTE).hallazgos
    assert hallazgo == aplicar(carga, pagina, PRINCIPIANTE)[0]
    assert revisar(pagina, INTERMEDIO).hallazgos == ()
    aplicador = Aplicador(CapaEdicion(), Ajustes(OpcionesFiltro()))
    assert aplicador.aplicar(hallazgo.accion)
    assert aplicador.ajustes.filtro == OpcionesFiltro(longitud_min_mm=5.0, tolerancia_mm=0.5)
    # Sin filtros no hay nada que simplificar.
    assert not Aplicador(CapaEdicion(), Ajustes()).aplicar(hallazgo.accion)


def test_puntuacion_y_orden() -> None:
    lineas = [segmento((30, 20), (30, 60)), segmento((32, 20), (32, 60))]
    pagina = hoja(*lineas, segmento((80, 20), (80, 22)))
    pagina = replace(pagina, malla=pagina.malla.con_puntos([(10, 10), (0, 50)]))
    revision = revisar(pagina, EXPERTO)
    assert [h.severidad for h in revision.hallazgos] == [
        Severidad.ERROR, Severidad.ERROR, Severidad.AVISO, Severidad.SUGERENCIA]
    assert [h.zona.fila0 for h in revision.hallazgos[:2]] == [0, 32]
    assert revision.puntuacion == 100 - 15 - 15 - 5 - 1
    assert revision.contar(Severidad.ERROR) == 2
    assert Revision(revision.hallazgos * 10).puntuacion == 0


def test_mensajes_en_otro_idioma() -> None:
    hallazgo, = aplicar(bordes, suelta((0, 30)), EXPERTO)
    assert hallazgo.mensaje.en(contenido("ca")) != hallazgo.mensaje


# Origen de los puntos en cada clase de dibujo.
def test_origen_con_edicion() -> None:
    linea = segmento((30, 20), (30, 60))
    pagina = hoja(linea)
    malla = MallaPuntos(PAGINA).con_puntos(
        [*linea[:20], (29, 30), (28, 30), (80, 10), (80, 11), (80, 12), (90, 90)])
    vigente = pagina.origen.vigente(malla)
    assert len(vigente.elementos) == 2  # la línea, con lo añadido, y el trazo suelto
    assert vigente.puntos[28, 30] == vigente.puntos[30, 20]
    assert (30, 50) not in vigente.puntos and (90, 90) not in vigente.puntos


def test_origen_de_una_imagen() -> None:
    imagen = np.full((400, 300, 3), 255, np.uint8)
    imagen[100:104, 50:250] = 0
    imagen[300:304, 50:250] = 0
    proceso = Proceso(imagen, PAGINA)
    proceso.poner_rotulos([Rotulo.crear("Ebro", Rectangulo(130, 180, 40, 20), Origen.MANUAL)])
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    assert set(resultado.origen.puntos) == set(
        map(tuple, np.argwhere(resultado.malla.matriz).tolist()))
    clases = sorted(e.clase.name for e in resultado.origen.elementos)
    assert clases == ["CLAVE", "LINEA", "LINEA"]


def _grafica() -> PaginaGrafica:
    estado = EstadoGrafica(
        (DatosFuncion((DatosTramo("libre", {"expresion": "1/x"}),)),), (), PAGINA,
        DatosVentana("-5", "5", "-5", "5", "1", "1"),
        OpcionesGrafica(), Tabla.ESPANOL)
    terminada = terminar(estado)
    return componer(terminada.estudios, terminada.grafica, estado.opciones, Tabla.ESPANOL)[-1]


def _estadistica() -> PaginaGrafica:
    datos = leer_texto("Curso;Chicos;Chicas\nPrimero;12;14\nSegundo;10,5;9\nTercero;8;13")
    return componer_grafico(
        dibujar_grafico(datos, OpcionesGrafico(TipoGrafico.LINEAS), PAGINA), Tabla.ESPANOL)[-1]


@pytest.mark.parametrize("crear", [_grafica, _estadistica])
def test_los_calculados_no_tienen_restos(crear) -> None:
    pagina = crear()
    clases = {e.clase for e in pagina.origen.elementos}
    assert {Clase.LINEA} < clases or crear is _grafica
    assert aplicar(fragmentos, pagina, PRINCIPIANTE) == []
    assert aplicar(pequenos, pagina, PRINCIPIANTE) == []
    # Arriba solo llega la flecha del eje; abajo puede haber claves, que sí cuentan.
    assert all(h.zona.fila0 > 0 for h in aplicar(bordes, pagina, PRINCIPIANTE))
    assert not any(
        e.identificador.startswith("suelto") for e in pagina.origen.vigente(pagina.malla).elementos)


def test_claves_de_mas_y_pendientes() -> None:
    registro = Registro()
    dibujadas = dibujar_claves(
        MallaPuntos(PAGINA), [ClaveGrafica("a", 10 + 10 * i, 40) for i in range(9)])
    registro.claves(replace(dibujadas, avisos=("No cabe.",)))
    pagina = PaginaGrafica(dibujadas.malla, origen=registro.mapa(dibujadas.malla))
    assert aplicar(claves, pagina, PRINCIPIANTE)[0].accion.tipo is TipoAccion.DIVIDIR
    assert aplicar(claves, pagina, INTERMEDIO) == []
    pendiente, = aplicar(pendientes, pagina, INTERMEDIO)
    assert (pendiente.mensaje, pendiente.accion.panel) == ("No cabe.", Panel.ROTULOS)


def test_tarda_menos_de_un_segundo() -> None:
    malla = MallaPuntos(PAGINA)
    azar = np.random.default_rng(1)
    registro = Registro(filtrable=True)
    for i in range(100):
        f0, c0 = int(azar.integers(malla.filas)), int(azar.integers(malla.columnas))
        f1 = int(np.clip(f0 + azar.integers(-25, 26), 0, malla.filas - 1))
        c1 = int(np.clip(c0 + azar.integers(-25, 26), 0, malla.columnas - 1))
        camino = segmento((f0, c0), (f1, c1))
        malla = malla.con_puntos(camino)
        registro.linea(f"l{i}", f"la línea {i}", camino, borrable=True)
    assert (malla.columnas, malla.filas) == (94, 136)
    pagina = PaginaGrafica(malla, origen=registro.mapa(malla))
    inicio = perf_counter()
    revision = revisar(pagina, PRINCIPIANTE)
    segundos = perf_counter() - inicio
    assert revision.hallazgos and segundos < 1.0, f"{segundos:.2f} s"
