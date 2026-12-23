"""Páginas braille del estudio: texto con la leyenda y, detrás, la gráfica."""

from collections.abc import Sequence

from imabraille.i18n import Contenido
from imabraille.nucleo.braille.maquetacion import Bloque, Estilo, maquetar
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.braille.traductor import Traductor
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.documento_braille import PaginaBraille, PaginaGrafica
from imabraille.nucleo.regiones.modelo import Trama

from .descripcion import describir_decimal, describir_funcion, describir_valor, enumerar
from .ejes import CADA_LARGA
from .grafica import GraficaTactil, OpcionesGrafica
from .informe import Seccion, redactar, redactar_cortes
from .notacion import NOTACIONES, Notacion
from .puntos import ClasePunto, PuntoNotable, nombre_simbolo
from .regiones import RegionFuncion, describir_region
from .resultados import Estudio
from .textos import texto

_CLASES = {
    ClasePunto.INCLUIDO: "pt_incluido", ClasePunto.EXCLUIDO: "pt_excluido",
    ClasePunto.MAXIMO: "pt_maximo", ClasePunto.MINIMO: "pt_minimo",
    ClasePunto.RAIZ: "pt_raiz", ClasePunto.INFLEXION: "pt_inflexion",
    ClasePunto.CORTE: "pt_corte",
}
NOMBRES_TRAMA = {
    Trama.DISPERSO: "disperso", Trama.DENSO: "denso", Trama.HORIZONTAL: "horizontal_trama",
    Trama.VERTICAL: "vertical_trama", Trama.DIAGONAL: "diagonal",
    Trama.CUADRICULA: "cuadricula_trama",
}


def componer(
    estudios: Sequence[Estudio], grafica: GraficaTactil, opciones: OpcionesGrafica,
    tabla: Tabla, titulo: str = "", notacion: Notacion = NOTACIONES[0],
    geometria: Sequence[Seccion] = (),
) -> list[PaginaBraille]:
    """Páginas de texto, en el idioma de la tabla, y la gráfica en la última.

    Primero el estudio de cada función, después sus cortes, la geometría que comparte los ejes,
    si la hay, y, al final, la leyenda.
    """
    traductor = Traductor()
    idioma = contenido_de(tabla)
    bloques: list[Bloque] = []

    def escribir(frase: str, estilo: Estilo) -> None:
        bloques.append(Bloque(traductor.a_braille(frase, tabla), estilo, frase))

    escribir(titulo or _titulo(grafica, idioma), Estilo.TITULO)
    for curva, estudio in zip(grafica.modelo.curvas, estudios):
        if grafica.modelo.varias:
            estilo = texto(f"{curva.estilo.value}_estilo", idioma)
            escribir(
                texto("funcion_varias", idioma, funcion=curva.clave, estilo=estilo), Estilo.TITULO)
        escribir(texto("formula", idioma), Estilo.TITULO)
        formula = notacion.formula(
            curva.funcion, idioma, lambda t: traductor.a_braille(t, tabla))
        # En tinta, con palabras sea cual sea la notación: un renglón por tramo en las dos.
        palabras = describir_funcion(curva.funcion, idioma).split("\n")
        bloques += [
            Bloque(mascaras, texto=tramo) for mascaras, tramo in zip(formula, palabras, strict=True)]
        escribir(texto("estudio", idioma), Estilo.TITULO)
        for seccion in redactar(curva.funcion, estudio, idioma)[1:]:  # la primera es la fórmula
            escribir(seccion.titulo, Estilo.PARRAFO)
            for frase in seccion.frases:
                escribir(frase, Estilo.LISTA)
    if grafica.modelo.varias:
        cortes = redactar_cortes(grafica.cortes, idioma)
        escribir(cortes.titulo, Estilo.TITULO)
        for frase in cortes.frases:
            escribir(frase, Estilo.LISTA)
    for seccion in geometria:
        escribir(seccion.titulo, Estilo.TITULO)
        for frase in seccion.frases:
            escribir(frase, Estilo.LISTA)
    for titulo_bloque, frases in textos_grafica(grafica, opciones, idioma):
        escribir(titulo_bloque, Estilo.TITULO)
        for frase in frases:
            escribir(frase, Estilo.LISTA)
    pagina = grafica.escala.pagina
    hojas = maquetar(bloques, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
    return [*hojas, PaginaGrafica(grafica.malla, origen=grafica.origen)]


def _titulo(grafica: GraficaTactil, idioma: Contenido) -> str:
    claves = [c.clave for c in grafica.modelo.curvas]
    if grafica.modelo.varias:
        return texto("titulo_varias", idioma, nombres=enumerar(claves, idioma))
    return texto("titulo", idioma, nombre=claves[0])


def textos_grafica(
    grafica: GraficaTactil, opciones: OpcionesGrafica, idioma: Contenido
) -> list[tuple[str, list[str]]]:
    """Lo que hay que saber para leer la gráfica, por apartados con su título.

    Son la ventana, las líneas y las regiones, si las hay, los símbolos y los puntos.
    """
    partes = [(texto("ventana", idioma), _ventana(grafica, idioma))]
    if grafica.modelo.varias:
        partes.append((texto("lineas", idioma), _lineas(grafica, idioma)))
    if grafica.regiones:
        frases = [_region(r, idioma) for r in grafica.regiones]
        partes.append((texto("regiones", idioma), frases))
    return [
        *partes,
        (texto("simbolos", idioma), _leyenda(grafica, opciones, idioma)),
        (texto("puntos", idioma), _puntos(grafica, idioma)),
    ]


def frases_lectura(grafica: GraficaTactil, idioma: Contenido) -> list[str]:
    """Escala, líneas y regiones: lo necesario para leer el dibujo, sin nada del estudio."""
    frases = _ventana(grafica, idioma)[1:]  # la primera dice en qué página está
    if grafica.modelo.varias:
        frases += _lineas(grafica, idioma)
    return frases + [_region(r, idioma) for r in grafica.regiones]


def _lineas(grafica: GraficaTactil, idioma: Contenido) -> list[str]:
    """Estilo de cada función y cómo se reconoce en el dibujo."""
    frases = [
        texto(
            "ley_curva", idioma, estilo=texto(f"{c.estilo.value}_estilo", idioma), funcion=c.clave)
        for c in grafica.modelo.curvas
    ]
    if grafica.claves and grafica.escala.pagina.distancia_mm == DISTANCIA_LETRAS_MM:
        frases.append(texto("ley_claves", idioma))
    elif grafica.claves:
        claves = enumerar([c.texto for c in grafica.claves], idioma)
        frases.append(texto("ley_rombos", idioma, claves=claves))
    return frases


def _region(region: RegionFuncion, idioma: Contenido) -> str:
    descrita = describir_region(region, idioma)
    return texto(
        "ley_region", idioma, trama=texto(NOMBRES_TRAMA[region.trama], idioma),
        region=f"{region.nombre}, {descrita}" if region.nombre else descrita)


def _ventana(grafica: GraficaTactil, idioma: Contenido) -> list[str]:
    e, v = grafica.escala, grafica.escala.ventana

    def n(numero: float) -> str:
        return describir_decimal(numero, idioma)

    ejes = (
        ("x", v.x_min, v.x_max, v.paso_x, e.mm_por_unidad_x),
        ("y", v.y_min, v.y_max, v.paso_y, e.mm_por_unidad_y),
    )
    frases = [texto("pagina_siguiente", idioma)]
    frases += [
        texto("rango", idioma, eje=eje, desde=n(desde), hasta=n(hasta))
        for eje, desde, hasta, _, _ in ejes
    ]
    frases += [
        texto(
            "marcas", idioma, eje=eje, paso=n(paso), larga=n(CADA_LARGA * paso),
            mm=n(round(paso * unidad, 1)),
        )
        for eje, _, _, paso, unidad in ejes
    ]
    return frases + [
        texto("eje_en_borde", idioma, eje=eje, otro=otro, n=n(donde))
        for eje, otro, donde in (("x", "y", e.y_del_eje_x), ("y", "x", e.x_del_eje_y)) if donde
    ]


def _leyenda(grafica: GraficaTactil, opciones: OpcionesGrafica, idioma: Contenido) -> list[str]:
    """Solo los símbolos que hay en la gráfica."""
    usados = {nombre_simbolo(p) for p in grafica.puntos if p.dibujado}
    claves = ["flecha"]
    claves += [f"ley_{s}" for s in ("incluido", "excluido", "notable") if s in usados]
    if grafica.modelo.varias:
        claves = [c.replace("ley_notable", "ley_notable_varias") for c in claves]
    if any(a.eje is None for a in grafica.asintotas):
        claves.append("ley_asintota")
    if opciones.cuadricula:
        claves.append("ley_cuadricula")
    return [texto(clave, idioma) for clave in claves] + [
        texto("asintota_en_eje", idioma, eje=eje)
        for eje in sorted({a.eje for a in grafica.asintotas if a.eje})
    ]


def _puntos(grafica: GraficaTactil, idioma: Contenido) -> list[str]:
    return [_punto(p, idioma) for p in grafica.puntos] or [texto("sin_puntos", idioma)]


def _punto(p: PuntoNotable, idioma: Contenido) -> str:
    simbolo = f"sim_{nombre_simbolo(p)}" if p.dibujado else "sin_simbolo"
    frase = texto(
        "punto", idioma, x=describir_valor(p.x, idioma), y=describir_valor(p.y, idioma),
        clases=", ".join(texto(_CLASES[c], idioma) for c in p.clases),
        simbolo=texto(simbolo, idioma),
    )
    if not p.claves:
        return frase
    quienes = "de_una" if len(p.claves) == 1 else "de_varias"
    return texto(quienes, idioma, claves=enumerar(p.claves, idioma), punto=frase)
