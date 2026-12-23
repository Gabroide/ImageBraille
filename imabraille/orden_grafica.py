"""Orden `grafica`: estudio y gráfica táctil de una función desde la línea de órdenes."""

import argparse
import re
from collections.abc import Callable
from pathlib import Path

from imabraille.i18n import Mensaje
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.canales import CanalArchivo
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import FORMATOS_IMAGEN, Formato, completar_ruta, exportar
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.estudio import estudiar
from imabraille.nucleo.funciones.expresiones import interpretar, leer_numero
from imabraille.nucleo.funciones.grafica import OpcionesGrafica, dibujar
from imabraille.nucleo.funciones.modelo import Funcion, Grafica, Limite, Tramo
from imabraille.nucleo.funciones.paginas import componer
from imabraille.nucleo.funciones.tinta import dibujar_tinta
from imabraille.nucleo.funciones.ventana import crear_ventana, ventana_automatica
from imabraille.nucleo.pagina import FORMATOS, Pagina
from imabraille.nucleo.pantallas.exportar import a_png
from imabraille.nucleo.pantallas.perfiles import PERFILES

TABLAS = {
    "espanol": Tabla.ESPANOL,
    "contraido": Tabla.ESPANOL_CONTRAIDO,
    "catalan": Tabla.CATALAN,
    "euskera": Tabla.EUSKERA,
    "gallego": Tabla.GALLEGO,
}


def anadir_orden(ordenes: "argparse._SubParsersAction[argparse.ArgumentParser]") -> None:
    """Añade la orden al analizador de argumentos."""
    grafica = ordenes.add_parser("grafica", help="estudia una función y dibuja su gráfica")
    grafica.add_argument(
        "expresion", nargs="+",
        help="por ejemplo x^3-3x; si empieza por menos, entre paréntesis. A trozos, una por "
        'tramo, entre comillas y con su condición: "x^2 si x<0" "x+1 si 0<=x<2"',
    )
    grafica.add_argument("--papel", choices=sorted(FORMATOS), default="A4")
    grafica.add_argument(
        "--tabla", choices=TABLAS, default="espanol", help="tabla braille e idioma del estudio"
    )
    grafica.add_argument(
        "--rango", type=float, nargs=4, metavar=("X_MIN", "X_MAX", "Y_MIN", "Y_MAX"),
        help="parte del plano que se dibuja; si falta, se elige sola",
    )
    grafica.add_argument("--salida", type=Path, required=True, help="archivo .ibe, .brf o .bra")
    grafica.add_argument("--tinta", type=Path, help="archivo .png con la gráfica en tinta")
    grafica.add_argument(
        "--pantalla", type=Path, help="archivo .png con un píxel por pin para la pantalla táctil")
    grafica.add_argument(
        "--aparato", choices=sorted(PERFILES), default="dot_pad_320",
        help="modelo de la pantalla táctil")


def leer_tramo(texto: str) -> Tramo:
    """«x^2», «x^2 si x<0» o «x+1 si 0<=x<2». Lanza `ValueError`."""
    expresion, _, condicion = texto.partition(" si ")
    tramo = Tramo(interpretar(expresion))
    if not condicion:
        return tramo
    partes = re.split("(<=|>=|<|>)", condicion.replace(" ", ""))
    match partes:
        case ["x", "<" | "<=" as signo, valor]:
            return Tramo(tramo.expresion, superior=_limite(valor, signo))
        case ["x", ">" | ">=" as signo, valor]:
            return Tramo(tramo.expresion, inferior=_limite(valor, signo))
        case [desde, "<" | "<=" as uno, "x", "<" | "<=" as otro, hasta]:
            return Tramo(tramo.expresion, _limite(desde, uno), _limite(hasta, otro))
    raise ValueError(
        f"La condición «{condicion}» no es válida. Ejemplos: x<0, x>=2, 0<=x<2.")


def _limite(valor: str, signo: str) -> Limite:
    return Limite(leer_numero(valor), incluido=signo.endswith("="))


def escribir_aviso(aviso: Mensaje | None) -> None:
    """Escribe en la consola el aviso de que algo no se ha podido anotar, si lo hay."""
    if aviso is not None:
        print(f"Aviso: {aviso}")


def orden_grafica(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    """Guarda el estudio y la gráfica; sin rango, con la ventana automática."""
    pagina = Pagina.desde_formato(argumentos.papel)
    funcion = Funcion(tuple(map(leer_tramo, argumentos.expresion)))
    modelo, estudios = Grafica.de(funcion), (estudiar(funcion),)
    opciones = OpcionesGrafica()
    if argumentos.rango:
        ventana = crear_ventana(*argumentos.rango, pagina)
    else:
        ventana = ventana_automatica(modelo, estudios, pagina)
    grafica = dibujar(modelo, estudios, ventana, opciones, pagina)
    paginas = componer(estudios, grafica, opciones, TABLAS[argumentos.tabla])
    salida, formato = completar_ruta(argumentos.salida, FORMATOS_IMAGEN, Formato.IBE)
    datos = exportar(paginas, pagina, formato)
    if formato is Formato.IBE:
        decodificar(datos).a_paginas(pagina)
    CanalArchivo(salida).enviar(datos, "Gráfica")
    if formato is Formato.IBE:
        escribir_aviso(registrar([datos], Procedencia("Gráfica"), pagina.modelo))
    for aviso in grafica.avisos:
        print(f"Aviso: {aviso}")
    print(f"Guardado en {salida}: {len(paginas) - 1} página(s) de texto y la gráfica.")
    if argumentos.tinta:
        tinta = argumentos.tinta.with_suffix(".png")
        CanalArchivo(tinta).enviar(dibujar_tinta(grafica), "Gráfica en tinta")
        print(f"Gráfica en tinta guardada en {tinta}.")
    if argumentos.pantalla:
        # Se dibuja otra vez, con el mismo rango, para los pines del aparato.
        perfil = PERFILES[argumentos.aparato]
        rango = (ventana.x_min, ventana.x_max, ventana.y_min, ventana.y_max)
        pines = dibujar(
            modelo, estudios, crear_ventana(*rango, perfil.pagina), opciones, perfil.pagina)
        archivo = argumentos.pantalla.with_suffix(".png")
        CanalArchivo(archivo).enviar(a_png(pines.malla), "Pantalla táctil")
        for aviso in (*perfil.avisos, *pines.avisos):
            print(f"Aviso: {aviso}")
        print(f"Gráfica para {perfil.nombre} guardada en {archivo}.")
    return 0
