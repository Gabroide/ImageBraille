"""Fichas: cabecera, reparto de ejercicios y gráficos, alumno, solucionario y PDF."""

from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium
import pytest

from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.fichas import exportar_ficha_microcapsulado, exportar_ficha_tinta
from imabraille.nucleo.aula.alumnado import Alumno, Grupo
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.conversion_documento import EstadoDocumento
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto, comprobar_documento
from imabraille.nucleo.estadistica.entrada import DatosEscritos
from imabraille.nucleo.estadistica.estado import DatosGrafico, EstadoEstadistica
from imabraille.nucleo.fichas.composicion import componer, componer_microcapsulado
from imabraille.nucleo.fichas.formato import guardar_ficha
from imabraille.nucleo.fichas.identificador import ELEMENTO, identificar
from imabraille.nucleo.fichas.modelo import (
    Cabecera, Ejercicio, ErrorFicha, Ficha, MaterialArchivo, Version,
)
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.funciones.definicion import DatosTramo, DatosVentana
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.hojas.ajustes import AjustesHojas
from imabraille.nucleo.hojas.marcas import dibujo_numero
from imabraille.nucleo.lectura.modelo import Documento, Parrafo
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.microcapsulado import PaginaMixta
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.proyecto import (
    EstadoProyecto, Proyecto, ProyectoDocumento, guardar_proyecto,
)
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

PAGINA = Pagina.desde_formato("A4", distancia_mm=2.5)
CABECERA = Cabecera("Funciones", "Matemáticas", "3.º B", "7 de mayo")
GRAFICA = EstadoGrafica(
    (DatosFuncion((DatosTramo("cuadratica"),)),), (), PAGINA,
    DatosVentana("-4", "4", "-2", "10", "1", "2"), OpcionesGrafica(), Tabla.ESPANOL)


def _ficha(*ejercicios: Ejercicio, **campos) -> Ficha:
    return Ficha(CABECERA, ejercicios, **{"pagina": PAGINA} | campos)


def _material(tmp_path: Path, proyecto=GRAFICA) -> MaterialArchivo:
    ruta = tmp_path / "parábola.imabraille"
    guardar_proyecto(proyecto, ruta)
    return MaterialArchivo(ruta)


def _imagen(pagina: Pagina = PAGINA, **campos) -> Proyecto:
    imagen = np.full((300, 200, 3), 255, np.uint8)
    cv2.line(imagen, (20, 150), (180, 150), (0, 0, 0), 5)
    preajuste = next(iter(PREAJUSTES.values()))
    estado = EstadoProyecto(
        "mapa.png", pagina, preajuste.preproceso, preajuste.filtro, {}, frozenset(), frozenset())
    return Proyecto(cv2.imencode(".png", imagen)[1].tobytes(), replace(estado, **campos))


def _braille(texto: str, tabla: Tabla = Tabla.ESPANOL) -> tuple[int, ...]:
    return tuple(Traductor().a_braille(texto, tabla))


def _tinta(hoja: PaginaTexto) -> str:
    return " ".join(hoja.tinta)


# Texto.
def test_cabecera_en_las_tres_primeras_lineas() -> None:
    hoja, = componer(_ficha(Ejercicio("Calcula 2 + 2.")))
    assert hoja.tinta[:4] == ("Funciones", "Matemáticas, 3.º B", "7 de mayo Nombre:", "")
    assert hoja.lineas[0] == _braille("Funciones")
    assert hoja.lineas[2] == _braille("7 de mayo Nombre:")
    # Sangría, signo de número, 1 y punto.
    assert hoja.lineas[4][:5] == (0, 0, *_braille("1."))
    assert hoja.lineas[4][2] == 0b111100


def test_cabecera_sin_asignatura_conserva_sus_lineas() -> None:
    hoja, = componer(Ficha(Cabecera("Repaso"), (Ejercicio("Lee."),), PAGINA))
    assert hoja.tinta[:5] == ("Repaso", "", "Nombre:", "", "1. Lee.")


def test_un_ejercicio_que_cabe_no_se_parte() -> None:
    alto = PAGINA.lineas_por_pagina
    ficha = _ficha(
        Ejercicio("Uno.", lineas_respuesta=alto - 10), Ejercicio("Dos.", lineas_respuesta=6),
        Ejercicio("Tres."))
    primera, segunda = componer(ficha)
    assert "1. Uno." in primera.tinta and "2. Dos." not in primera.tinta
    assert segunda.tinta[0] == "2. Dos."
    # Quedan las 6 líneas de respuesta y la que separa los ejercicios.
    assert segunda.tinta.index("3. Tres.") == 8


def test_un_ejercicio_mayor_que_la_pagina_sigue_en_la_siguiente() -> None:
    frases = "\n".join(f"Frase {n}." for n in range(PAGINA.lineas_por_pagina + 5))
    hojas = componer(_ficha(Ejercicio(frases)))
    assert len(hojas) == 2
    assert hojas[0].tinta[4] == "1. Frase 0."  # detrás de la cabecera
    comprobar_documento(hojas, PAGINA)


def test_alumno_con_su_nombre_y_su_tabla() -> None:
    alumno = Alumno("Ana", Grupo("3.º B"), Tabla.CATALAN)
    ficha = Ficha(
        replace(CABECERA, curso="3 B"), (Ejercicio("Què és això?", solucion="Res."),), PAGINA)
    hoja, = componer(ficha, alumno=alumno)
    assert hoja.tinta[2] == "7 de mayo Nom: Ana"
    assert hoja.lineas[2] == _braille("7 de mayo Nom: Ana", Tabla.CATALAN)
    assert hoja.lineas[4][2:] == _braille("1. Què és això?", Tabla.CATALAN)
    assert "Res." not in _tinta(hoja)


def test_solucionario() -> None:
    ficha = _ficha(
        Ejercicio("Calcula.", lineas_respuesta=5, solucion="Cuatro."), Ejercicio("Otra."))
    hoja, = componer(ficha, Version.SOLUCIONARIO)
    assert hoja.tinta[2:] == (
        "7 de mayo Solucionario", "", "1. Calcula.", "Solución: Cuatro.", "", "2. Otra.")
    hoja, = componer(ficha, Version.SOLUCIONARIO, Alumno("Ana", Grupo("B")))
    assert hoja.tinta[2] == "7 de mayo Solucionario de Ana"


# Gráficos.
@pytest.mark.parametrize("distancia", [2.5, 2.0])
def test_grafico_en_la_pagina_siguiente_con_su_identificador(
    tmp_path: Path, distancia: float
) -> None:
    pagina = replace(PAGINA, distancia_mm=distancia)
    material = _material(tmp_path, replace(GRAFICA, pagina=pagina))
    hojas = componer(_ficha(
        Ejercicio("Suma."), Ejercicio("Halla el vértice.", material), Ejercicio("Resta."),
        pagina=pagina))
    comprobar_documento(hojas, pagina)
    texto, grafica, final = hojas
    assert "2. Halla el vértice." in texto.tinta and final.tinta == ("3. Resta.",)
    # Dice la escala, pero nada del estudio ni de la página en la que está.
    assert "va de -4" in _tinta(texto).replace("menos ", "-")
    assert "mínimo" not in _tinta(texto) and "siguiente" not in _tinta(texto)
    suyos = sorted(p for p, e in grafica.origen.puntos.items() if ELEMENTO in e)
    fila, columna = (min(p[n] for p in suyos) for n in (0, 1))
    signo = dibujo_numero(2, distancia, Tabla.ESPANOL)
    assert sorted((f - fila, c - columna) for f, c in suyos) == sorted(
        map(tuple, np.argwhere(signo).tolist()))
    assert all(grafica.malla.tiene(*p) for p in suyos)
    assert len(exportar(hojas, pagina, Formato.IBE)) > 0


def test_identificador_busca_otro_sitio_o_avisa() -> None:
    malla = MallaPuntos(PAGINA)
    lleno = [(f, c) for f in range(malla.filas) for c in range(malla.columnas)]
    arriba = malla.con_puntos(p for p in lleno if p[0] < 50)
    nueva = identificar(PaginaGrafica(arriba), 1, Tabla.ESPANOL)
    assert not nueva.malla.matriz[50].any() and nueva.malla.matriz[-3:, :5].any()
    with pytest.raises(ErrorFicha, match="no deja sitio"):
        identificar(PaginaGrafica(malla.con_puntos(lleno)), 1, Tabla.ESPANOL)


def test_imagen_con_rotulos_lleva_su_leyenda_en_el_enunciado(tmp_path: Path) -> None:
    rotulo = Rotulo.crear("Río Ebro", Rectangulo(60, 60, 60, 20))
    ficha = _ficha(Ejercicio("Sitúa.", _material(tmp_path, _imagen(rotulos=(rotulo,)))))
    texto, grafica = componer(ficha)
    assert "a: Río Ebro" in texto.tinta
    assert grafica.imagen and grafica.malla.contar() > 50


def test_estadistica_con_claves_y_sin_medidas(tmp_path: Path) -> None:
    estado = EstadoEstadistica(
        DatosEscritos("lunes;3\nmartes;5"), DatosGrafico(), True,
        PAGINA, Tabla.ESPANOL)
    texto, _ = componer(_ficha(Ejercicio("¿Qué día?", _material(tmp_path, estado))))
    assert "martes" in _tinta(texto) and "Media" not in _tinta(texto)


def test_documento_conserva_sus_paginas_en_la_tabla_de_la_ficha(tmp_path: Path) -> None:
    documento = Documento("Cuento", [Parrafo("Había una vez.")])
    proyecto = ProyectoDocumento(
        b"x", documento, EstadoDocumento.inicial(documento, "cuento.txt", PAGINA))
    ficha = _ficha(Ejercicio("Lee.", _material(tmp_path, proyecto)), tabla=Tabla.ESPANOL_CONTRAIDO)
    for hojas in (componer(ficha), componer_microcapsulado(ficha)):
        assert len(hojas) == 2
        assert hojas[1].lineas[0][2:] == _braille("Había una vez.", Tabla.ESPANOL_CONTRAIDO)


def test_varias_hojas_dicen_el_ejercicio_en_las_instrucciones(tmp_path: Path) -> None:
    estado = replace(GRAFICA, hojas=AjustesHojas(180, 200, filas=1, columnas=2))
    hojas = componer(_ficha(Ejercicio("Mira.", _material(tmp_path, estado))))
    comprobar_documento(hojas, PAGINA)
    assert "Ejercicio 1" in _tinta(hojas[1])
    assert sum(isinstance(h, PaginaGrafica) for h in hojas) == 3  # la guía y dos hojas


def test_otro_papel_se_adapta_salvo_con_edicion_a_mano(tmp_path: Path) -> None:
    otra = Pagina.desde_formato("A4", horizontal=True)
    for proyecto in (replace(GRAFICA, pagina=otra), _imagen(otra)):
        ficha = _ficha(Ejercicio("Mira.", _material(tmp_path, proyecto)))
        comprobar_documento(componer(ficha), PAGINA)
    editada = _imagen(otra, anadidos=frozenset({(1, 1)}))
    with pytest.raises(ErrorFicha, match="Ejercicio 1: .*editados a mano"):
        componer(_ficha(Ejercicio("Mira.", _material(tmp_path, editada))))


def test_edicion_a_mano_en_el_mismo_papel(tmp_path: Path) -> None:
    estado = replace(GRAFICA, anadidos=frozenset({(90, 3)}))
    ficha = _ficha(Ejercicio("Mira.", _material(tmp_path, estado)))
    assert componer(ficha)[1].malla.tiene(90, 3)
    # No se puede hacer de nuevo más pequeño: conserva su página.
    assert [type(h) for h in componer_microcapsulado(ficha)] == [PaginaTexto, PaginaGrafica]


def test_error_del_material_dice_el_ejercicio(tmp_path: Path) -> None:
    ficha = _ficha(Ejercicio("Uno."), Ejercicio("Dos.", MaterialArchivo(tmp_path / "no.imabraille")))
    for operacion in (lambda: componer(ficha), lambda: guardar_ficha(ficha, tmp_path / "f")):
        with pytest.raises(ErrorFicha, match="Ejercicio 2: No se puede leer «no.imabraille»"):
            operacion()
    assert not (tmp_path / "f").exists()


# PDF.
def test_microcapsulado_en_la_misma_pagina(tmp_path: Path) -> None:
    ficha = _ficha(
        Ejercicio("Halla el vértice.", _material(tmp_path), lineas_respuesta=2),
        Ejercicio("Suma."))
    mixta, final = componer_microcapsulado(ficha)
    assert isinstance(mixta, PaginaMixta) and final.tinta == ("2. Suma.",)
    assert mixta.texto.tinta[0] == "Funciones" and "1. Halla el vértice." in mixta.texto.tinta
    margen = mixta.grafica.malla.pagina.margen_superior_mm
    # El gráfico empieza debajo de todo el texto y de las dos líneas de respuesta.
    assert margen == PAGINA.margen_superior_mm + 10 * (len(mixta.texto.lineas) + 3)
    ruta = tmp_path / "ficha.pdf"
    exportar_ficha_microcapsulado(ficha, ruta)
    documento = pdfium.PdfDocument(ruta.read_bytes())
    assert len(documento) == 2
    escala = 4
    negro = documento[0].render(scale=escala * 25.4 / 72).to_numpy()[:, :, 0] < 128
    corte = int((margen - 3) * escala)
    texto = int((PAGINA.margen_superior_mm + 10 * len(mixta.texto.lineas) - 3) * escala)
    assert negro[:texto].any() and not negro[texto:corte].any() and negro[corte:].any()


def test_microcapsulado_sin_sitio_pasa_a_otra_pagina(tmp_path: Path) -> None:
    material = _material(tmp_path)
    antes = Ejercicio("Uno.", lineas_respuesta=PAGINA.lineas_por_pagina // 2)
    primera, mixta = componer_microcapsulado(_ficha(antes, Ejercicio("Dos.", material)))
    assert "2. Dos." not in primera.tinta and mixta.texto.tinta[0] == "2. Dos."
    # Si ni en una página nueva queda sitio, el gráfico va detrás.
    largo = Ejercicio("Dos.", material, lineas_respuesta=PAGINA.lineas_por_pagina - 8)
    assert isinstance(componer_microcapsulado(_ficha(largo))[-1], PaginaGrafica)


def test_copia_en_tinta(tmp_path: Path) -> None:
    ficha = _ficha(Ejercicio("Halla.", _material(tmp_path), solucion="En el origen."))
    ruta = tmp_path / "ficha.pdf"
    exportar_ficha_tinta(ficha, ruta, Version.SOLUCIONARIO)
    documento = pdfium.PdfDocument(ruta.read_bytes())
    assert len(documento) == 2
    assert "En el origen." in documento[0].get_textpage().get_text_range()
