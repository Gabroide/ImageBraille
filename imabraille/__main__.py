"""Línea de órdenes de ImaBraille. Sin argumentos abre la interfaz gráfica."""

import argparse
import sys
from collections.abc import Callable
from dataclasses import replace
from multiprocessing import freeze_support
from pathlib import Path

from imabraille import __version__
from imabraille.i18n import activar
from imabraille.impresion.anotacion import registrar
from imabraille.impresion.calibracion import pagina_calibracion
from imabraille.impresion.canales import (
    PUERTO_PREDETERMINADO,
    TIEMPO_LIMITE_PREDETERMINADO,
    CanalArchivo,
    CanalColaWindows,
    CanalTCP,
    ErrorEnvio,
    listar_colas,
)
from imabraille.impresion.decodificador import decodificar
from imabraille.impresion.exportadores import FORMATOS_IMAGEN, Formato, completar_ruta, exportar
from imabraille.impresion.index_v5 import generar_trabajo
from imabraille.nucleo.aula.registro import Procedencia
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.configuracion import cargar_configuracion, ruta_configuracion, ruta_registro
from imabraille.nucleo.conversion_documento import ConversorDocumento, EstadoDocumento
from imabraille.nucleo.documento_braille import PaginaTexto
from imabraille.nucleo.errores import anotar, explicar_archivo, iniciar_registro
from imabraille.nucleo.filtros import Preajuste, buscar_preajuste
from imabraille.nucleo.lectura.carga import EXTENSIONES, cargar
from imabraille.nucleo.pagina import DISTANCIAS_MM, FORMATOS, Pagina
from imabraille.nucleo.proceso import Proceso
from imabraille.orden_grafica import TABLAS, anadir_orden, escribir_aviso, orden_grafica
from imabraille.orden_lote import anadir_lote, orden_lote
from imabraille.orden_pruebas import ORDENES_PRUEBA, anadir_pruebas


def crear_analizador() -> argparse.ArgumentParser:
    """Devuelve el analizador de argumentos de la línea de órdenes."""
    analizador = argparse.ArgumentParser(
        prog="imabraille",
        description="Convierte las líneas de una imagen en un gráfico táctil braille.",
    )
    analizador.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    ordenes = analizador.add_subparsers(dest="orden", title="órdenes")

    ordenes.add_parser("impresoras", help="lista las colas de impresión instaladas")

    calibrar = ordenes.add_parser("calibrar", help="genera la página de calibración")
    calibrar.add_argument("--papel", choices=sorted(FORMATOS), default="A4")
    calibrar.add_argument(
        "--distancia", type=float, choices=DISTANCIAS_MM, default=2.0,
        help="distancia entre puntos en mm",
    )
    calibrar.add_argument("--salida", type=Path, required=True, help="archivo .prn")

    anadir_pruebas(ordenes)

    convertir = ordenes.add_parser("convertir", help="convierte una imagen o un documento en un archivo")
    convertir.add_argument(
        "origen", type=Path, help=f"imagen o documento ({', '.join(EXTENSIONES)})")
    convertir.add_argument(
        "--preajuste", default="dibujo",
        help="dibujo, diagrama, mapa o fotografia (basta el principio del nombre)",
    )
    convertir.add_argument("--papel", choices=sorted(FORMATOS), default="A4")
    convertir.add_argument(
        "--distancia", type=float, choices=DISTANCIAS_MM, default=2.0,
        help="distancia entre puntos en mm",
    )
    convertir.add_argument(
        "--tabla", choices=TABLAS, default="espanol", help="tabla braille del documento")
    convertir.add_argument(
        "--salida", type=Path, required=True,
        help="archivo .prn para una imagen; .ibe, .brf o .bra para un documento",
    )
    convertir.add_argument(
        "--vista", action="store_true", help="muestra la imagen convertida en braille Unicode"
    )

    anadir_lote(ordenes)
    anadir_orden(ordenes)

    imprimir = ordenes.add_parser("imprimir", help="envía un archivo .ibe o .prn a la impresora")
    imprimir.add_argument("archivo", type=Path)
    destino = imprimir.add_mutually_exclusive_group(required=True)
    destino.add_argument("--cola", help="nombre de la cola de Windows")
    destino.add_argument("--red", metavar="EQUIPO:PUERTO", help="impresora en la red")
    imprimir.add_argument(
        "--tiempo", type=float, default=TIEMPO_LIMITE_PREDETERMINADO,
        help="tiempo límite de la conexión de red, en segundos",
    )
    return analizador


def _orden_impresoras(_argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    colas = listar_colas()
    if not colas:
        print("No hay colas de impresión instaladas.")
    for cola in colas:
        print(cola)
    return 0


def _orden_calibrar(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    pagina = Pagina.desde_formato(argumentos.papel, distancia_mm=argumentos.distancia)
    datos = generar_trabajo(pagina_calibracion(pagina), pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, "Calibración")
    print(
        f"Calibración guardada en {argumentos.salida}: {argumentos.papel}, "
        f"{argumentos.distancia:g} mm, {pagina.columnas} columnas × {pagina.filas} filas, "
        f"CH{pagina.caracteres_por_linea} LP{pagina.lineas_por_pagina}."
    )
    return 0


def _orden_convertir(argumentos: argparse.Namespace, _preguntar: Callable[[str], str]) -> int:
    preajuste = buscar_preajuste(argumentos.preajuste)
    pagina = Pagina.desde_formato(argumentos.papel, distancia_mm=argumentos.distancia)
    if argumentos.origen.suffix.lower() in EXTENSIONES:
        return _convertir_documento(argumentos, preajuste, pagina)
    proceso = Proceso.desde_archivo(argumentos.origen, pagina)
    resultado = proceso.ejecutar(preajuste.preproceso, preajuste.filtro)
    datos = generar_trabajo(resultado.malla, pagina)
    decodificar(datos).a_malla(pagina)
    CanalArchivo(argumentos.salida).enviar(datos, argumentos.origen.stem)
    escribir_aviso(registrar([datos], _procedencia(argumentos.origen), pagina.modelo))
    if argumentos.vista:
        # Al redirigir la salida, Windows usa una codificación sin signos braille.
        sys.stdout.reconfigure(encoding="utf-8")
        print(resultado.malla.a_texto_braille())
    print(
        f"{argumentos.origen.name} ({preajuste.nombre}): {len(resultado.detectadas)} líneas "
        f"detectadas, {len(resultado.conservadas)} conservadas, "
        f"{resultado.malla.contar()} puntos en {argumentos.papel} a {argumentos.distancia:g} mm."
    )
    if proceso.importacion is not None:
        for rotulo in proceso.rotulos:
            print(f"Clave {rotulo.clave}: {rotulo.texto}")
        for aviso in (*proceso.importacion.avisos, *resultado.avisos_claves):
            print(f"Aviso: {aviso}")
    for aviso in resultado.conversion.avisos:
        print(
            f"Aviso: líneas {aviso.lineas[0]} y {aviso.lineas[1]} a un solo punto de distancia "
            f"cerca de la fila {aviso.fila + 1}, columna {aviso.columna + 1}."
        )
    print(f"Guardado en {argumentos.salida}.")
    return 0


def _convertir_documento(
    argumentos: argparse.Namespace, preajuste: Preajuste, pagina: Pagina
) -> int:
    if argumentos.vista:
        raise ValueError("--vista solo sirve para imágenes. Quítelo para convertir un documento.")
    documento = cargar(argumentos.origen)
    estado = replace(
        EstadoDocumento.inicial(documento, argumentos.origen.name, pagina),
        tabla=TABLAS[argumentos.tabla],
    ).con_preajuste(preajuste.nombre)
    resultado = ConversorDocumento(documento).convertir(estado)
    if not resultado.paginas:
        raise ValueError(f"«{argumentos.origen.name}» no tiene nada que convertir.")
    salida, formato = completar_ruta(argumentos.salida, FORMATOS_IMAGEN, Formato.IBE)
    datos = exportar(resultado.paginas, pagina, formato)
    if formato is Formato.IBE:
        decodificar(datos).a_paginas(pagina)
    CanalArchivo(salida).enviar(datos, argumentos.origen.stem)
    if formato is Formato.IBE:
        escribir_aviso(registrar([datos], _procedencia(argumentos.origen), pagina.modelo))
    print(resultado.resumen())
    print(f"Guardado en {salida}.")
    return 0


def _procedencia(origen: Path) -> Procedencia:
    return Procedencia.de(origen.stem, origen.resolve())


def _canal_red(texto: str, tiempo: float) -> CanalTCP:
    equipo, separador, puerto = texto.rpartition(":")
    if not separador:
        return CanalTCP(texto, PUERTO_PREDETERMINADO, tiempo)
    if not equipo or not puerto.isdigit() or not 0 < int(puerto) < 65536:
        raise ErrorEnvio(f"Destino de red no válido: «{texto}». Use EQUIPO:PUERTO.")
    return CanalTCP(equipo, int(puerto), tiempo)


def _orden_imprimir(argumentos: argparse.Namespace, preguntar: Callable[[str], str]) -> int:
    try:
        datos = argumentos.archivo.read_bytes()
    except OSError as error:
        raise ErrorEnvio(f"No se puede leer «{argumentos.archivo}». {explicar_archivo(error)}") from None
    trabajo = decodificar(datos)
    if argumentos.cola:
        canal, destino = CanalColaWindows(argumentos.cola), f"la cola «{argumentos.cola}»"
    else:
        canal = _canal_red(argumentos.red, argumentos.tiempo)
        destino = f"{canal.equipo}:{canal.puerto}"
    de_texto = sum(isinstance(hoja, PaginaTexto) for hoja in trabajo.paginas)
    resumen = (
        f"{argumentos.archivo.name}: {len(trabajo.paginas)} página(s), {de_texto} de texto, "
        f"{'a doble cara' if trabajo.doble_cara else 'a una cara'}, "
        f"gráficos a {trabajo.distancia_mm:g} mm, {trabajo.copias} copia(s)"
    )
    respuesta = preguntar(f"¿Enviar {resumen} a {destino}? [s/N] ")
    if respuesta.strip().lower() not in {"s", "si", "sí"}:
        print("Envío cancelado.")
        return 1
    canal.enviar(datos, argumentos.archivo.stem)
    # El archivo no dice para qué modelo se hizo.
    escribir_aviso(registrar(
        [datos], _procedencia(argumentos.archivo), "", canal, trabajo.copias))
    print(f"Enviado a {destino}.")
    return 0


_ORDENES = {
    "impresoras": _orden_impresoras,
    "calibrar": _orden_calibrar,
    **ORDENES_PRUEBA,
    "convertir": _orden_convertir,
    "lote": orden_lote,
    "grafica": orden_grafica,
    "imprimir": _orden_imprimir,
}


def main(
    argumentos: list[str] | None = None, preguntar: Callable[[str], str] = input
) -> int:
    """Punto de entrada de la línea de órdenes."""
    activar(cargar_configuracion(ruta_configuracion()).idiomas.interfaz)
    opciones = crear_analizador().parse_args(argumentos)
    iniciar_registro(ruta_registro())
    if opciones.orden is None:
        from imabraille.gui.aplicacion import abrir

        return abrir()
    try:
        return _ORDENES[opciones.orden](opciones, preguntar)
    except (ErrorEnvio, ErrorTraduccion, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - se anota y se avisa al usuario
        anotar("Error no previsto en la línea de órdenes", error)
        print(f"Error inesperado. Detalles en {ruta_registro()}.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    freeze_support()  # en el ejecutable, el proceso auxiliar de las funciones arranca por aquí
    raise SystemExit(main())
