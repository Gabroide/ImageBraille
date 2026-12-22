"""Gráficos en varias hojas: cuadrícula, cortes, marcas, guía, instrucciones y páginas."""

from collections.abc import Iterable
from dataclasses import replace

import numpy as np
import pytest

from imabraille.i18n import CASTELLANO
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import Formato, exportar
from imabraille.impresion.index_v5 import generar_documento
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.claves_graficas import ClaveGrafica, dibujar_claves
from imabraille.nucleo.conversion import segmento
from imabraille.nucleo.documento_braille import PaginaGrafica, PaginaTexto, comprobar_documento
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.hojas.division import (
    DESPLAZAMIENTO_MAX, Cuadricula, Division, ErrorHojas, PaginaGrande, dividir, zonas_indivisibles,
)
from imabraille.nucleo.hojas.guia import hoja_guia
from imabraille.nucleo.hojas.instrucciones import redactar_montaje
from imabraille.nucleo.hojas.marcas import Marcas, colocar_marcas, dibujo_numero
from imabraille.nucleo.hojas.montaje import OpcionesMontaje, montar
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.legibilidad.origen import Registro
from imabraille.nucleo.legibilidad.perfiles import PERFILES
from imabraille.nucleo.legibilidad.reglas import Zona, bordes
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import DISTANCIAS_MM, Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.rotulos.modelo import Rectangulo, Rotulo

A4 = Pagina.desde_formato("A4", distancia_mm=2.0)
A4_LETRAS = Pagina.desde_formato("A4", distancia_mm=2.5)
Punto = tuple[int, int]


def grafico(pagina: Pagina, *lineas: Iterable[Punto]) -> PaginaGrafica:
    """Un gráfico con una línea por recorrido."""
    malla, registro = MallaPuntos(pagina), Registro()
    for numero, camino in enumerate(map(list, lineas), 1):
        malla = malla.con_puntos(camino)
        registro.linea(f"l{numero}", f"la línea {numero}", camino)
    return PaginaGrafica(malla, origen=registro.mapa(malla))


def diagonal(pagina: Pagina) -> list[Punto]:
    return segmento((0, 0), (pagina.filas - 1, pagina.columnas - 1))


def graficas(paginas: Iterable) -> list[PaginaGrafica]:
    return [p for p in paginas if isinstance(p, PaginaGrafica)]


@pytest.mark.parametrize("distancia", DISTANCIAS_MM)
@pytest.mark.parametrize("solape", [0, 10, 15])
def test_dos_veces_y_media_el_ancho_son_tres_hojas(distancia: float, solape: float) -> None:
    hoja = Pagina.desde_formato("A4", distancia_mm=distancia)
    pagina = PaginaGrande.para_tamano(hoja, 2.5 * hoja.ancho_util_mm, 100, solape)
    assert pagina.cuadricula == Cuadricula(1, 3)
    assert (pagina.columnas - 1) * distancia >= 2.5 * hoja.ancho_util_mm


@pytest.mark.parametrize("distancia", DISTANCIAS_MM)
@pytest.mark.parametrize("solape", [0, 5, 10, 15])
@pytest.mark.parametrize("lugar", [(1, 2), (2, 1), (2, 2), (3, 3)])
def test_las_hojas_pedidas_cubren_todo_aunque_se_muevan_los_cortes(
    distancia: float, solape: float, lugar: tuple[int, int]
) -> None:
    hoja = Pagina.desde_formato("A4", distancia_mm=distancia)
    pagina = PaginaGrande.para_hojas(hoja, Cuadricula(*lugar), solape)
    assert pagina.cuadricula == Cuadricula(*lugar)
    division = dividir(pagina)
    cubierta = np.zeros((pagina.filas, pagina.columnas), dtype=int)
    for parte in division.hojas:
        z = parte.zona
        cubierta[z.fila0:z.fila1 + 1, z.columna0:z.columna1 + 1] += 1
        libres = (parte.columna > 0) + (parte.columna < lugar[1] - 1)
        assert z.columna1 - z.columna0 + 1 <= hoja.columnas - DESPLAZAMIENTO_MAX * libres
        libres = (parte.fila > 0) + (parte.fila < lugar[0] - 1)
        assert z.fila1 - z.fila0 + 1 <= hoja.filas - DESPLAZAMIENTO_MAX * libres
    assert cubierta.min() == 1


def test_limites_de_la_cuadricula() -> None:
    with pytest.raises(ErrorHojas, match="5 columnas"):
        PaginaGrande.para_tamano(A4, 4 * A4.ancho_util_mm, 100)
    with pytest.raises(ErrorHojas):
        Cuadricula(0, 1)
    with pytest.raises(ErrorHojas, match="solapamiento"):
        PaginaGrande.para_hojas(A4, Cuadricula(1, 2), 16)
    estrecha = Pagina(130, 120, 2.5, 40, 40)
    with pytest.raises(ErrorHojas, match="pequeña"):
        PaginaGrande.para_hojas(estrecha, Cuadricula(1, 2))


def test_las_paginas_de_texto_tienen_el_tamano_de_la_hoja() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 3))
    assert pagina.caracteres_por_linea == A4.caracteres_por_linea
    assert pagina.lineas_por_pagina == A4.lineas_por_pagina


def test_la_franja_coincide_en_las_dos_hojas() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2), 10)
    lineas = [diagonal(pagina), segmento((20, 0), (90, pagina.columnas - 1))]
    montaje = montar(grafico(pagina, *lineas))
    una, otra = graficas(montaje.paginas)[1:]
    ancho = montaje.division.hojas[0].zona.columna1 + 1
    assert pagina.solape == 5  # 10 mm
    franja = una.malla.matriz[:, ancho - 5:ancho].copy()
    repetida = otra.malla.matriz[:, :5].copy()
    # La esquina y el número solo están en la segunda hoja.
    assert franja[8:].any()
    assert (franja[8:] == repetida[8:]).all()
    assert (repetida[:8] | franja[:8] == repetida[:8]).all()


def test_el_corte_se_aparta_de_una_clave() -> None:
    pagina = PaginaGrande.para_hojas(A4_LETRAS, Cuadricula(1, 2), 10)
    ideal = dividir(pagina).cortes_columnas[0]
    claves = dibujar_claves(MallaPuntos(pagina), [ClaveGrafica("a", 40, ideal), ClaveGrafica(
        "l", 60, 10)])
    registro = Registro()
    registro.claves(claves)
    # La «a» es un solo punto: no se puede atravesar.
    assert dividir(pagina, zonas_indivisibles(PaginaGrafica(
        claves.malla, origen=registro.mapa(claves.malla)))).cortes_columnas == (ideal,)

    claves = dibujar_claves(MallaPuntos(pagina), [ClaveGrafica("mm", 40, ideal)])
    registro = Registro()
    registro.claves(claves)
    zonas = zonas_indivisibles(PaginaGrafica(claves.malla, origen=registro.mapa(claves.malla)))
    (zona,) = zonas
    assert zona.columna0 < ideal <= zona.columna1
    division = dividir(pagina, zonas)
    (corte,) = division.cortes_columnas
    assert corte != ideal and abs(corte - ideal) <= DESPLAZAMIENTO_MAX
    for linea in (corte, corte + pagina.solape):
        assert not zona.columna0 < linea <= zona.columna1
    assert not division.avisos


def test_aviso_si_el_corte_no_se_puede_apartar() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 1), 10)
    (ideal,) = dividir(pagina).cortes_filas
    division = dividir(pagina, [Zona(ideal - 10, 3, ideal + 10, 8)])
    assert division.cortes_filas == (ideal,)
    assert "filas de hojas 1 y 2" in division.avisos[0]


def test_un_rotulo_dibujado_no_se_corta() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2))
    rotulo = Rotulo.crear("Ebro", Rectangulo(10, 20, 30, 8))
    base = PaginaGrafica(MallaPuntos(pagina), encaje=Encaje(2.0, 4.0, 0.0), rotulos=(rotulo,))
    assert zonas_indivisibles(base) == []
    dibujado = replace(base, rotulos=(replace(rotulo, como_lineas=True),))
    assert zonas_indivisibles(dibujado) == [Zona(20, 12, 28, 42)]


def _uniones(malla: MallaPuntos, division: Division) -> tuple[Marcas, dict[int, set[Punto]]]:
    """Todas las marcas, y por separado las de unión de cada hoja."""
    con = colocar_marcas(malla, division, Tabla.ESPANOL)
    sin = colocar_marcas(malla, division, Tabla.ESPANOL, uniones=False)
    return con, {n: set(con.puntos[n] - sin.puntos[n]) for n in con.puntos}


@pytest.mark.parametrize("solape", [6, 10, 15])
def test_las_marcas_de_union_estan_en_el_mismo_sitio(solape: float) -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2), solape)
    division = dividir(pagina)
    marcas, uniones = _uniones(
        grafico(pagina, segmento((60, 20), (90, 150))).malla, division)
    assert uniones[1] == uniones[2]  # el mismo punto del gráfico: coinciden al superponerlas
    filas = {f for f, _ in uniones[1]}
    assert len(filas) == 3 and len(uniones[1]) == 9
    assert marcas.unidas == {(1, 2)} and not marcas.avisos


@pytest.mark.parametrize("solape", [0, 2, 4])
def test_sin_franja_las_marcas_se_continuan(solape: float) -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 1), solape)
    division = dividir(pagina)
    _, uniones = _uniones(MallaPuntos(pagina), division)
    una, otra = division.hojas
    assert {c for _, c in uniones[1]} == {c for _, c in uniones[2]}
    assert {f for f, _ in uniones[1]} == {una.zona.fila1 - n for n in range(3)}
    assert {f for f, _ in uniones[2]} == {otra.zona.fila0 + n for n in range(3)}


def test_en_una_cuadricula_las_marcas_no_caen_en_la_franja_de_otras_hojas() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 2), 15)
    division = dividir(pagina)
    marcas, uniones = _uniones(MallaPuntos(pagina), division)
    assert marcas.unidas == {(1, 2), (1, 3), (2, 4), (3, 4)}
    for hoja in division.hojas:
        z = hoja.zona
        en_zona = {
            p for suyas in uniones.values() for p in suyas
            if z.fila0 <= p[0] <= z.fila1 and z.columna0 <= p[1] <= z.columna1}
        assert en_zona == uniones[hoja.numero]


def test_las_marcas_no_pisan_el_dibujo_y_se_avisa() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2), 10)
    division = dividir(pagina)
    corte = division.cortes_columnas[0]
    # Una línea a lo largo de la franja la deja sin sitio, y otra pasa por la primera esquina.
    base = grafico(
        pagina, [(f, corte + 2) for f in range(pagina.filas)], [(3, c) for c in range(30)])
    marcas = colocar_marcas(base.malla, division, Tabla.ESPANOL)
    assert not marcas.unidas
    avisos = " ".join(marcas.avisos)
    assert "Faltan 3 marcas de unión entre las hojas 1 y 2" in avisos
    assert "La hoja 1 no lleva su número" in avisos
    assert "La hoja 1 no lleva la esquina" in avisos
    for puntos in marcas.puntos.values():
        assert not any(base.malla.tiene(*p) for p in puntos)
    frases = redactar_montaje(pagina, division, marcas, CASTELLANO)
    assert frases[-1] == "La hoja 2 va a la derecha de la hoja 1."
    assert "La hoja 1 no lleva su número: el dibujo ocupa su sitio." in frases


def test_numero_de_la_hoja() -> None:
    assert dibujo_numero(3, 2.0, Tabla.ESPANOL).tolist() == [
        [True, False, False, True, False, False, True]]
    # A 2,5 mm: signo de número (3-4-5-6) y «c» (1-4).
    assert dibujo_numero(3, 2.5, Tabla.ESPANOL).astype(int).tolist() == [
        [0, 1, 0, 1, 1], [0, 1, 0, 0, 0], [1, 1, 0, 0, 0]]


def test_numero_y_esquina_en_la_hoja_3() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 3))
    hoja = graficas(montar(grafico(pagina, [(100, 5)])).paginas)[3]
    puntos = set(map(tuple, np.argwhere(hoja.malla.matriz[:8, :30]).tolist()))
    esquina = {(n, 0) for n in range(5)} | {(0, n) for n in range(5)}
    assert puntos == esquina | {(2, 2), (2, 5), (2, 8)}


def test_instrucciones_de_dos_por_dos() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 2))
    division = dividir(pagina)
    marcas = colocar_marcas(MallaPuntos(pagina), division, Tabla.ESPANOL)
    frases = redactar_montaje(pagina, division, marcas, CASTELLANO)
    assert frases[0] == "El gráfico ocupa 4 hojas, en 2 filas y 2 columnas."
    assert "Las hojas vecinas repiten una franja de 10 milímetros, que se superpone." in frases
    assert frases[-3:] == [
        "La hoja 2 va a la derecha de la hoja 1; las marcas de unión coinciden.",
        "La hoja 3 va debajo de la hoja 1; las marcas de unión coinciden.",
        "La hoja 4 va a la derecha de la hoja 3 y debajo de la hoja 2; las marcas de unión "
        "coinciden."]


def test_paginas_del_montaje_por_el_decodificador() -> None:
    pagina = PaginaGrande.para_hojas(A4_LETRAS, Cuadricula(2, 2))
    montaje = montar(grafico(pagina, diagonal(pagina)), titulo="Mapa")
    texto = [p for p in montaje.paginas if isinstance(p, PaginaTexto)]
    assert montaje.paginas[:len(texto)] == tuple(texto)
    assert texto[0].tinta[0] == "Montaje del gráfico: Mapa"
    assert len(montaje.paginas) == len(texto) + 1 + 4
    comprobar_documento(montaje.paginas, A4_LETRAS)
    leidas = decodificar(generar_documento(montaje.paginas, A4_LETRAS)).a_paginas(A4_LETRAS)
    assert len(leidas) == len(montaje.paginas)
    for leida, hoja in zip(graficas(leidas), graficas(montaje.paginas), strict=True):
        assert (leida.malla.matriz == hoja.malla.matriz).all()
    assert exportar(montaje.paginas, A4_LETRAS, Formato.IBE)


def test_opciones_del_montaje() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2))
    montaje = montar(
        grafico(pagina, diagonal(pagina)), OpcionesMontaje(marcas=False, numeros=False, guia=False))
    assert len(graficas(montaje.paginas)) == 2
    tinta = " ".join(linea for p in montaje.paginas for linea in getattr(p, "tinta", ()))
    assert "guía" not in tinta and "coinciden" not in tinta and "número" not in tinta


def test_una_sola_hoja_no_lleva_nada_mas() -> None:
    pagina = PaginaGrande.para_tamano(A4, 100, 100)
    base = grafico(pagina, diagonal(pagina))
    (hoja,) = montar(base).paginas
    assert hoja.malla.pagina == A4
    assert hoja.malla.contar() == base.malla.contar()


def test_hoja_guia() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 2))
    base = grafico(pagina, segmento((60, 20), (60, 150)), segmento((60, 150), (100, 20)))
    division = dividir(pagina)
    guia, avisos = hoja_guia(base, division, A4, Tabla.ESPANOL)
    assert not avisos and guia.malla.pagina == A4
    matriz = guia.malla.matriz
    assert not (matriz[0].any() or matriz[-1].any() or matriz[:, 0].any() or matriz[:, -1].any())
    escala = min((A4.filas - 3) / (pagina.filas - 1), (A4.columnas - 3) / (pagina.columnas - 1))
    fila, columna = (round(c * escala) + 1 for c in (
        division.cortes_filas[0], division.cortes_columnas[0]))
    largo = round((pagina.filas - 1) * escala) + 1
    # Los límites son discontinuos: ni vacíos ni enteros.
    assert largo / 3 < matriz[:largo + 1, columna].sum() < largo
    assert matriz[round(60 * escala) + 1, round(50 * escala) + 1]
    # El número de cada hoja, en su esquina.
    for hoja in division.hojas:
        f, c = 3 + hoja.fila * (fila - 1), 3 + hoja.columna * (columna - 1)
        assert matriz[f, c:c + 3 * hoja.numero:3].all()


def test_la_guia_no_lleva_claves() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2))
    claves = dibujar_claves(MallaPuntos(pagina), [ClaveGrafica("a", 60, 40)])
    registro = Registro()
    registro.claves(claves)
    con = PaginaGrafica(claves.malla, origen=registro.mapa(claves.malla))
    sin = PaginaGrafica(MallaPuntos(pagina))
    division = dividir(pagina)
    assert (hoja_guia(con, division, A4, Tabla.ESPANOL)[0].malla.matriz == hoja_guia(
        sin, division, A4, Tabla.ESPANOL)[0].malla.matriz).all()


def test_imagen_editada_en_la_malla_grande() -> None:
    """La edición se hace antes de cortar y aparece en todas las hojas que comparten el punto."""
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2))
    imagen = np.full((300, 400, 3), 255, np.uint8)
    imagen[150:153, 20:380] = 0
    proceso = Proceso(imagen, pagina)
    antes = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    corte = dividir(pagina).cortes_columnas[0]
    fila = int(np.flatnonzero(antes.malla.matriz[:, corte + 1])[0])
    proceso.edicion.borrar(fila, corte + 1)
    proceso.edicion.poner(fila + 20, corte + 3)
    resultado = proceso.ejecutar(OpcionesPreproceso(), OpcionesFiltro())
    una, otra = graficas(montar(PaginaGrafica(
        resultado.malla, encaje=proceso.encaje, origen=resultado.origen)).paginas)[1:]
    for hoja, inicio in ((una, 0), (otra, corte)):
        assert not hoja.malla.tiene(fila, corte + 1 - inicio)
        assert hoja.malla.tiene(fila + 20, corte + 3 - inicio)
    # La imagen sigue en su sitio en la copia en tinta de la segunda hoja.
    assert otra.encaje.desplazamiento_x_mm == proceso.encaje.desplazamiento_x_mm - corte * 2.0


def test_edicion_en_la_malla_grande() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(2, 2))
    edicion = CapaEdicion()
    edicion.poner(pagina.filas - 1, pagina.columnas - 1)
    assert edicion.aplicar(MallaPuntos(pagina)).tiene(pagina.filas - 1, pagina.columnas - 1)


def test_los_bordes_compartidos_no_son_un_error() -> None:
    pagina = PaginaGrande.para_hojas(A4, Cuadricula(1, 2))
    perfil = PERFILES["intermedio"]
    dentro = grafico(pagina, segmento((60, 20), (60, pagina.columnas - 20)))
    for hoja in graficas(montar(dentro).paginas):
        assert bordes(hoja.malla, hoja.origen, perfil) == []
    fuera = grafico(pagina, segmento((60, 20), (60, pagina.columnas - 1)))
    # En la última hoja sobran columnas: el dibujo no llega al borde del papel.
    arriba = grafico(pagina, segmento((0, 20), (60, 20)))
    assert bordes(*_malla_y_origen(graficas(montar(arriba).paginas)[1]), perfil)
    assert not bordes(*_malla_y_origen(graficas(montar(fuera).paginas)[2]), perfil)


def _malla_y_origen(hoja: PaginaGrafica):
    return hoja.malla, hoja.origen
