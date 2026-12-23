"""Editor de fichas sin ventana: filas, copias para un grupo, nombres y archivos."""

from dataclasses import replace
from pathlib import Path

import pytest

from imabraille.gui.aula.panel_pauta import leer_puntos
from imabraille.gui.graficas.paso_funciones import filas_funciones
from imabraille.impresion.exportadores import Formato
from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.caras import repartir
from imabraille.nucleo.documento_braille import PaginaGrafica
from imabraille.nucleo.fichas.composicion import componer
from imabraille.nucleo.fichas.filas import (
    campos_de, describir_material, describir_pagina, describir_pauta, fila_dato, fila_ejercicio,
)
from imabraille.nucleo.fichas.generacion import (
    MAX_NOMBRE, OpcionesFichas, Preparacion, Versiones, copias_de, guardar, limpiar_nombre,
    nombre_archivo, preparar,
)
from imabraille.nucleo.fichas.modelo import (
    Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialArchivo, MaterialIncrustado, Version,
)
from imabraille.nucleo.fichas.pautas import Pauta, TipoPauta
from imabraille.nucleo.fichas.variantes import ParametroVariable, Variantes
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.estado import DatosPlano, EstadoFigura
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import escribir_proyecto

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
GRUPO = Grupo("3.º B", id=1)
ALUMNOS = [Alumno(f"Alumno {n:02}", GRUPO, id=n) for n in range(1, 25)]
GRAFICA = EstadoGrafica(
    (DatosFuncion((DatosTramo("cuadratica"),), oculta=True),), (), PAGINA,
    DatosVentana("-4", "4", "-2", "10", "1", "2"), OpcionesGrafica(), Tabla.ESPANOL)
FIGURA = EstadoFigura(
    (DatosElemento("poligono", {"vertices": "A = 0; 0\nB = 6; 0\nC = 2; 5"}),),
    DatosPlano(), PAGINA, Tabla.ESPANOL)
DATO = ParametroVariable("a", "1", "9")


def _material(estado=GRAFICA) -> MaterialIncrustado:
    return MaterialIncrustado("gráfica.imabraille", escribir_proyecto(estado))


def _variantes() -> Variantes:
    campo = next(c for c in campos_de(GRAFICA) if c.campo == "c")
    return Variantes((DATO,), (campo.variable("{a}"),))


def _ficha(*ejercicios: Ejercicio) -> Ficha:
    return Ficha(
        Cabecera("Funciones"), ejercicios or (Ejercicio("Calcula {a} + 2.", variantes=None),),
        PAGINA, semilla=7)


def _preparar(ficha: Ficha, versiones: Versiones, para, alumnos=ALUMNOS) -> Preparacion:
    return preparar(
        ficha, copias_de(ficha, versiones, para, alumnos), lambda _a: None, lambda: False)


# Filas.
def test_fila_con_material_y_variantes() -> None:
    ejercicio = Ejercicio(
        "Representa\nla función.", _material(), 3, "Es una parábola.", variantes=_variantes())
    material = describir_material(GRAFICA, Escritura.PALABRAS)
    assert material.startswith("gráfica de ") and material.endswith("ocultas al alumno")
    assert fila_ejercicio(3, ejercicio, material) == (
        f"Ejercicio 3: Representa la función; material: {material}; 3 líneas de respuesta; "
        "con solución escrita; con variantes")


def test_fila_con_pauta_y_enunciado_largo() -> None:
    fila = fila_ejercicio(1, Ejercicio("palabra " * 40, pauta=Pauta(TipoPauta.EJES)))
    assert fila.endswith("palabra…; pauta: ejes vacíos")
    assert len(fila) < 130


def test_descripcion_de_pautas_y_figura() -> None:
    puntos = leer_puntos("1; 2\n\n 3 ;4\n5; 0\n")
    assert puntos == (("1", "2"), ("3", "4"), ("5", "0"))
    pauta = Pauta(TipoPauta.UNIR, puntos=puntos, ejes=True)
    assert describir_pauta(pauta) == "puntos para unir, 3 puntos, con ejes"
    assert describir_material(FIGURA).startswith("figura: ")


def test_un_punto_sin_separador_se_rechaza() -> None:
    with pytest.raises(ErrorFicha):
        Pauta(TipoPauta.UNIR, puntos=leer_puntos("1 2\n3; 4"))


def test_filas_de_los_datos_que_cambian() -> None:
    assert fila_dato(DATO, True) == "a: de 1 a 9, de 1 en 1, distinto de 0"
    lista = ParametroVariable("b", lista=("2", "4"))
    assert fila_dato(lista) == "b: uno de estos valores: 2; 4"


def test_filas_de_los_campos() -> None:
    campo = campos_de(GRAFICA)[0]
    assert campo.es(campo.variable("{a}"))
    assert campo.fila(None).endswith("no cambia")
    assert campo.fila("{a}").endswith("cambia, {a}")
    vertices, *_resto = campos_de(FIGURA)
    assert "\n" not in vertices.fila(None)


def test_lo_oculto_se_dice_en_el_asistente() -> None:
    visible = replace(GRAFICA.funciones[0], oculta=False)
    antes, despues = (filas_funciones(["f"], [f])[0] for f in (visible, GRAFICA.funciones[0]))
    assert "oculta" not in antes and "oculta" in despues


def test_descripcion_de_cada_pagina() -> None:
    hojas = componer(_ficha(Ejercicio("Mira.", _material())), Version.ALUMNO)
    textos = [describir_pagina(h, n, len(hojas)) for n, h in enumerate(hojas, 1)]
    assert textos[0] == f"Página 1 de {len(hojas)}: texto"
    grafica = next(i for i, h in enumerate(hojas) if isinstance(h, PaginaGrafica))
    assert "gráfico, " in textos[grafica] and textos[grafica].endswith(" puntos")


# Copias.
def test_resumen_para_un_grupo() -> None:
    ficha = _ficha(Ejercicio("Mira.", _material(), variantes=_variantes()))
    preparacion = _preparar(ficha, Versiones.ALUMNO, GRUPO)
    documentos = preparacion.documentos()
    reparto = repartir(documentos, False)
    assert len(documentos) == 24
    assert preparacion.resumen(reparto).startswith(f"24 fichas, {len(reparto.hojas)} hojas.")
    assert len(reparto.hojas) == sum(map(len, documentos))
    assert len({tuple(h.tinta for h in d if hasattr(h, "tinta")) for d in documentos}) > 1 or (
        len({d[-1].malla.contar() for d in documentos}) > 1)


def test_las_dos_versiones_van_por_separado() -> None:
    preparacion = _preparar(_ficha(), Versiones.LAS_DOS, GRUPO, ALUMNOS[:2])
    assert [c.version for c in preparacion.copias] == [Version.ALUMNO] * 2 + [
        Version.SOLUCIONARIO] * 2
    resumen = preparacion.resumen(repartir(preparacion.documentos(), False))
    assert resumen.startswith("2 fichas, 2 solucionarios, 4 hojas.")


def test_solo_los_alumnos_del_grupo() -> None:
    otra = Alumno("Otra", Grupo("4 A", id=2), id=99)
    copias = copias_de(_ficha(), Versiones.ALUMNO, GRUPO, [otra, *ALUMNOS[:3]])
    assert [c.alumno for c in copias] == ALUMNOS[:3]
    assert [c.alumno for c in copias_de(_ficha(), Versiones.ALUMNO, otra, ALUMNOS)] == [otra]
    assert [c.alumno for c in copias_de(_ficha(), Versiones.ALUMNO, None, ALUMNOS)] == [None]


def test_grupo_o_ficha_sin_nada() -> None:
    with pytest.raises(ErrorFicha, match="no tiene alumnos"):
        copias_de(_ficha(), Versiones.ALUMNO, GRUPO, [])
    with pytest.raises(ErrorFicha, match="ningún ejercicio"):
        copias_de(replace(_ficha(), ejercicios=()), Versiones.ALUMNO, None, [])


def test_una_copia_con_error_no_para_las_demas(tmp_path: Path) -> None:
    ficha = _ficha(Ejercicio("Mira.", MaterialArchivo(tmp_path / "no está.imabraille")))
    preparacion = _preparar(ficha, Versiones.ALUMNO, GRUPO, ALUMNOS[:2])
    assert preparacion.documentos() == ()
    resumen = preparacion.resumen(repartir((), False))
    assert resumen.startswith("0 fichas, 0 hojas.")
    assert "Con error, y no se harán: 2." in resumen and "Alumno 02 - Funciones: " in resumen


# Archivos.
@pytest.mark.parametrize("texto, limpio", [
    ("Ana López", "Ana López"), ('a/b\\c:d*e?f"g<h>i|j', "a b c d e f g h i j"),
    ("..", "_"), ("CON", "_CON"), ("lpt1.txt", "_lpt1.txt"), ("fin. ", "fin"),
    ("uno\ndos\t", "uno dos"), ("x" * 200, "x" * MAX_NOMBRE),
])
def test_nombres_sin_caracteres_problematicos(texto: str, limpio: str) -> None:
    assert limpiar_nombre(texto) == limpio


def test_nombre_de_cada_archivo() -> None:
    ficha = replace(_ficha(), cabecera=Cabecera("Tema 1/2: áreas"))
    alumno = Alumno("Ana López", GRUPO, id=1)
    assert nombre_archivo(ficha, Version.ALUMNO, alumno) == "Ana López - Tema 1 2 áreas"
    assert nombre_archivo(ficha, Version.SOLUCIONARIO, None) == "Tema 1 2 áreas - Solucionario"


@pytest.mark.parametrize("formato", list(Formato))
def test_guardar_un_archivo_por_alumno(tmp_path: Path, formato: Formato) -> None:
    iguales = [Alumno("Ana", GRUPO, id=1), Alumno("Ana", GRUPO, id=2)]
    preparacion = _preparar(
        _ficha(Ejercicio("Mira.", _material())), Versiones.ALUMNO, GRUPO, iguales)
    carpeta = tmp_path / "salida"
    informe = guardar(
        preparacion, carpeta, OpcionesFichas(formato, numerar=True), lambda _a: None,
        lambda: False)
    assert not informe.errores
    archivos = sorted(carpeta.iterdir())
    assert len(archivos) == 2 and all(a.stat().st_size for a in archivos)
    assert {r.salida for r in informe.resultados} == set(archivos)


def test_cancelar(tmp_path: Path) -> None:
    ficha = _ficha()
    copias = copias_de(ficha, Versiones.ALUMNO, GRUPO, ALUMNOS)
    hechas = []
    preparacion = preparar(ficha, copias, hechas.append, lambda: len(hechas) >= 3)
    assert preparacion.informe.cancelado
    completa = _preparar(ficha, Versiones.ALUMNO, GRUPO, ALUMNOS[:2])
    informe = guardar(completa, tmp_path, OpcionesFichas(), lambda _a: None, lambda: True)
    assert informe.cancelado and not list(tmp_path.iterdir())


def test_carpeta_que_no_se_puede_usar(tmp_path: Path) -> None:
    (tmp_path / "ocupado").write_text("x")
    with pytest.raises(ErrorFicha, match="carpeta de salida"):
        guardar(_preparar(_ficha(), Versiones.ALUMNO, None), tmp_path / "ocupado",
                OpcionesFichas(), lambda _a: None, lambda: False)
