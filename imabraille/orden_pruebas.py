"""Órdenes que generan las páginas de prueba física: texto, símbolos, claves, tramas y estilos."""

import argparse
from collections.abc import Callable
from pathlib import Path

from imabraille.impresion.canales import CanalArchivo
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.index_v5 import generar_documento, generar_trabajo
from imabraille.impresion.microcapsulado import OpcionesMicrocapsulado, generar_microcapsulado
from imabraille.impresion.prueba_claves import prueba_claves
from imabraille.impresion.prueba_cmu import FORMULAS, prueba_cmu
from imabraille.impresion.prueba_doble_cara import prueba_doble_cara
from imabraille.impresion.prueba_estilos import TRAMA as TRAMA_ESTILOS
from imabraille.impresion.prueba_estilos import prueba_estilos
from imabraille.impresion.prueba_hojas import SOLAPE_MM, prueba_hojas
from imabraille.impresion.prueba_microcapsulado import (
    GROSORES_MM, ROTULO, prueba_microcapsulado,
)
from imabraille.impresion.prueba_mixta import prueba_texto_mixto
from imabraille.impresion.prueba_simbolos import prueba_simbolos
from imabraille.impresion.prueba_tramas import prueba_tramas
from imabraille.nucleo.claves_graficas import DISTANCIA_LETRAS_MM
from imabraille.nucleo.pagina import FORMATOS, Pagina
from imabraille.nucleo.regiones.tramas import ORDEN_AUTOMATICO


def anadir_pruebas(ordenes: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    """Añade las órdenes al analizador de argumentos."""
    for nombre, ayuda in (
        ("prueba-mixta", "genera una prueba con texto, gráfico y texto"),
        ("prueba-simbolos", "genera una prueba con los símbolos de las gráficas"),
        ("prueba-claves", "genera una prueba con claves braille dentro de un gráfico"),
        ("prueba-tramas", "genera una prueba con las texturas de las regiones"),
        ("prueba-estilos", "genera una prueba con tres funciones, una asíntota y una región"),
        ("prueba-doble-cara", "genera una prueba con texto numerado a doble cara y un gráfico"),
        ("prueba-hojas", "genera una prueba con un gráfico repartido en 2 por 2 hojas"),
        ("prueba-cmu", "genera una prueba con fórmulas en código matemático braille"),
        ("prueba-microcapsulado", "genera un PDF de prueba para papel microcapsulado"),
    ):
        orden = ordenes.add_parser(nombre, help=ayuda)
        orden.add_argument("--papel", choices=sorted(FORMATOS), default="A4")
        orden.add_argument("--salida", type=Path, required=True, help="archivo .ibe o, en la de microcapsulado, .pdf")


def _orden_mixta(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    paginas = prueba_texto_mixto(pagina)
    datos = generar_documento(paginas, pagina)
    decodificar(datos).a_paginas(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba mixta")
    print(
        f"Prueba mixta guardada en {argumentos.salida}: {argumentos.papel}, "
        f"{len(paginas)} páginas (texto, gráfico y texto)."
    )
    return 0


def _orden_simbolos(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    datos = generar_trabajo(prueba_simbolos(pagina), pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de símbolos")
    print(
        f"Prueba de símbolos guardada en {argumentos.salida}: {argumentos.papel}. De arriba "
        "abajo: una fila de puntos incluidos, otra de excluidos y otra de notables; una "
        "asíntota; un eje con marcas, larga cada 5; y una curva que va de un punto incluido, a "
        "la izquierda, a uno excluido."
    )
    return 0


def _orden_claves(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel, distancia_mm=DISTANCIA_LETRAS_MM)
    datos = generar_trabajo(prueba_claves(pagina), pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de claves")
    print(
        f"Prueba de claves guardada en {argumentos.salida}: {argumentos.papel}. De arriba abajo: "
        "el abecedario en tres filas, de la a a la i, de la j a la r y de la s a la z; las claves "
        "aa, ab, ak, ba y bz; dos líneas cortas con una guía entre ellas que lleva a la clave r; "
        "y una línea larga con la clave m debajo."
    )
    return 0


def _orden_tramas(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    datos = generar_trabajo(prueba_tramas(pagina), pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de tramas")
    izquierda, derecha = (trama.value for trama in ORDEN_AUTOMATICO[:2])
    print(
        f"Prueba de tramas guardada en {argumentos.salida}: {argumentos.papel}. Seis cuadrados. "
        "Arriba, de izquierda a derecha: punteado disperso, punteado denso y rayado horizontal. "
        "Debajo: rayado vertical, rayado diagonal y cuadrícula. Al final, dos rectángulos que "
        f"comparten un lado: {izquierda} y {derecha}."
    )
    return 0


def _orden_estilos(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel, distancia_mm=DISTANCIA_LETRAS_MM)
    datos = generar_trabajo(prueba_estilos(pagina), pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de estilos")
    print(
        f"Prueba de estilos guardada en {argumentos.salida}: {argumentos.papel}. Tres funciones "
        "con su clave a la derecha: a, una recta continua; b, una parábola discontinua; y c, una "
        "senoide punteada. Los cruces llevan un aspa. A la izquierda, una asíntota vertical de "
        f"puntos muy espaciados. Entre la recta y la parábola, {TRAMA_ESTILOS.value}."
    )
    return 0


def _orden_doble_cara(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    reparto = prueba_doble_cara(pagina)
    datos = generar_documento(reparto.caras, pagina, doble_cara=reparto.doble_cara)
    decodificar(datos).a_paginas(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de doble cara")
    print(
        f"Prueba de doble cara guardada en {argumentos.salida}: {argumentos.papel}. "
        f"{reparto.resumen()} Primera hoja: páginas 1 y 2. Segunda: página 3 y reverso en blanco. "
        "Tercera: un gráfico, que es la página 4 pero no lleva número, y reverso en blanco. "
        "Cuarta: páginas 5 y 6. El número va arriba a la derecha."
    )
    return 0


def _orden_hojas(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel, distancia_mm=DISTANCIA_LETRAS_MM)
    montaje = prueba_hojas(pagina)
    datos = generar_documento(montaje.paginas, pagina)
    decodificar(datos).a_paginas(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de hojas")
    print(
        f"Prueba de hojas guardada en {argumentos.salida}: {argumentos.papel}, "
        f"{len(montaje.paginas)} páginas. Primero, las instrucciones de montaje; después, la hoja "
        "guía, con el gráfico completo reducido; y al final, las 4 hojas, en 2 filas y 2 columnas, "
        f"que repiten una franja de {SOLAPE_MM:g} mm. El gráfico es un marco con sus dos "
        "diagonales y una circunferencia en el centro."
    )
    for aviso in montaje.avisos:
        print(f"Aviso: {aviso}")
    return 0


def _orden_cmu(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    paginas = prueba_cmu(pagina)
    datos = generar_documento(paginas, pagina)
    decodificar(datos).a_paginas(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de fórmulas")
    print(
        f"Prueba de fórmulas guardada en {argumentos.salida}: {argumentos.papel}, "
        f"{len(paginas)} páginas. Primero, {len(FORMULAS)} fórmulas numeradas en código matemático "
        "braille; después, en página aparte, las mismas en LaTeX, para compararlas:")
    for numero, latex in enumerate(FORMULAS, 1):
        print(f"{numero}. {latex}")
    return 0


def _orden_microcapsulado(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel)
    datos, avisos = generar_microcapsulado(
        [prueba_microcapsulado(pagina)], OpcionesMicrocapsulado(pagina, argumentos.papel))
    CanalArchivo(argumentos.salida).enviar(datos, "Prueba de microcapsulado")
    grosores = ", ".join(f"{grosor:g}".replace(".", ",") for grosor in GROSORES_MM)
    print(
        f"Prueba de microcapsulado guardada en {argumentos.salida}: {argumentos.papel}. Imprímala "
        "al 100 %, con tóner o tinta con carbono. De arriba abajo: tres líneas continuas de "
        f"{grosores} mm de grosor; cuatro estilos, que son continua, discontinua, punteada y "
        "asíntota; seis cuadrados con las tramas punteado disperso, punteado denso, rayado "
        "horizontal, rayado vertical, rayado diagonal y cuadrícula, de tres en tres; los símbolos "
        f"incluido, excluido y notable; y el rótulo «{ROTULO}» en braille."
    )
    for aviso in avisos:
        print(f"Aviso: {aviso}")
    return 0


ORDENES_PRUEBA = {
    "prueba-mixta": _orden_mixta,
    "prueba-simbolos": _orden_simbolos,
    "prueba-claves": _orden_claves,
    "prueba-tramas": _orden_tramas,
    "prueba-estilos": _orden_estilos,
    "prueba-doble-cara": _orden_doble_cara,
    "prueba-hojas": _orden_hojas,
    "prueba-cmu": _orden_cmu,
    "prueba-microcapsulado": _orden_microcapsulado,
}
