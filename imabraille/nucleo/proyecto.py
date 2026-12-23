"""Proyectos `.imabraille`: ZIP con un JSON con el trabajo hecho y el archivo original.

La versión 1 guarda una imagen; la 2, un documento con sus imágenes; la 3, una gráfica, sin
archivo original; la 4, una gráfica con varias funciones, regiones u otro estilo de línea. La 5,
una imagen con rótulos; la 6, con tramas o nombres de regiones. La 7, una figura geométrica, y la
8, un gráfico estadístico, sin archivo original. La 9, un dibujo SVG, con sus capas ocultas y su
tamaño. La 10, una figura con ventana, estilos de línea o los elementos más nuevos, y la 11, una
gráfica con geometría en los mismos ejes. La 12, una imagen o un dibujo ampliado o reducido. Cada una se guarda solo si hace falta; si no, la anterior.

La 13 es cualquiera de las anteriores, salvo la 2, en varias hojas: `version_base` dice cuál. La 14,
una gráfica o figura con algo oculto, también con `version_base`. La 15, una 2 con fórmulas.
"""

import io
import json
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.ampliacion import Ampliacion
from imabraille.nucleo.conversion_documento import EstadoDocumento, imagenes_de
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.estadistica.estado import EstadoEstadistica
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.hojas.ajustes import AjustesHojas, pagina_del_dibujo
from imabraille.nucleo.importacion.modelo import EXTENSIONES_VECTORIALES
from imabraille.nucleo.lectura.modelo import Documento
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
from imabraille.nucleo.proyecto_contenido import ContenidoGuardado
from imabraille.nucleo.proyecto_ocultos import hay_ocultos, poner_marcas, quitar_marcas
from imabraille.nucleo.regiones.modelo import EleccionRegion
from imabraille.nucleo.rotulos.modelo import Rotulo
from imabraille.nucleo.serializacion import DatosNoValidos, a_json, desde_json, escribir_seguro

EXTENSION = ".imabraille"
VERSION_IMAGEN = 1
VERSION_DOCUMENTO = 2
VERSION_GRAFICA = 3
VERSION_VARIAS = 4
VERSION_ROTULOS = 5
VERSION_REGIONES = 6
VERSION_FIGURA = 7
VERSION_ESTADISTICA = 8
VERSION_DIBUJO = 9
VERSION_FIGURA_VENTANA = 10
VERSION_GEOMETRIA = 11
VERSION_AMPLIACION = 12
VERSION_HOJAS = 13
VERSION_OCULTOS = 14
VERSION_FORMULAS = 15
_VERSIONES = range(VERSION_IMAGEN, VERSION_FORMULAS + 1)

# Versión desde la que se guarda cada campo de una imagen y su valor en las anteriores.
_DESDE_VERSION = {
    "rotulos": (VERSION_ROTULOS, []), "regiones": (VERSION_REGIONES, []),
    "capas_ocultas": (VERSION_DIBUJO, []), "tamano_real": (VERSION_DIBUJO, False),
    "ampliacion": (VERSION_AMPLIACION, None)}

_FORMAS_NUEVAS = {"vector", "parabola", "hiperbola", "rotulo"}  # desde la versión 10

# Los que se dibujan de nuevo al abrirlos, sin archivo original.
EstadoDibujo = EstadoGrafica | EstadoFigura | EstadoEstadistica

_ENTRADA_IMAGEN = "imagen"
_ENTRADA_DOCUMENTO = "documento"
_ENTRADA_IMAGEN_DOCUMENTO = "imagenes/{}"
_ENTRADA_JSON = "proyecto.json"


class ProyectoNoValido(ValueError):
    """El archivo no se puede abrir como proyecto; el mensaje es para el usuario."""


@dataclass(frozen=True)
class EstadoProyecto:
    """Todo lo que se guarda salvo la imagen. Dos estados iguales no tienen cambios."""

    nombre_imagen: str
    pagina: Pagina
    preproceso: OpcionesPreproceso
    filtro: OpcionesFiltro
    manuales: dict[str, bool]
    borrados: frozenset[tuple[int, int]]
    anadidos: frozenset[tuple[int, int]]
    rotulos: tuple[Rotulo, ...] = ()
    regiones: tuple[EleccionRegion, ...] = ()
    capas_ocultas: frozenset[str] = frozenset()  # solo en un dibujo, como `tamano_real`
    tamano_real: bool = False
    ampliacion: Ampliacion | None = None
    hojas: AjustesHojas | None = None  # si se reparte en varias; `pagina` es cada hoja

    def __post_init__(self) -> None:
        comprobar_puntos(
            self.borrados | self.anadidos, pagina_del_dibujo(self.pagina, self.hojas))


@dataclass(frozen=True)
class Proyecto:
    """Imagen original, tal como estaba en su archivo, y estado del trabajo."""

    datos_imagen: bytes
    estado: EstadoProyecto

    def crear_proceso(self) -> Proceso:
        """Proceso con la imagen, sus rótulos, sus tramas y la edición manual.

        Lanza `ImagenNoValida` o `ErrorImportacion`.
        """
        proceso = Proceso.desde_datos(
            self.datos_imagen, self.estado.nombre_imagen, self.estado.pagina,
            tamano_real=self.estado.tamano_real, ampliacion=self.estado.ampliacion)
        if self.estado.hojas is not None:
            proceso = proceso.con_hojas(
                self.estado.hojas, self.estado.tamano_real, self.estado.ampliacion)
        proceso.edicion.borrados = self.estado.borrados
        proceso.edicion.anadidos = self.estado.anadidos
        proceso.poner_rotulos(self.estado.rotulos)
        proceso.elecciones = self.estado.regiones
        return proceso


@dataclass(frozen=True)
class ProyectoDocumento:
    """Archivo original, contenido leído de él y estado del trabajo.

    Al abrir se usa el contenido guardado: el original de un HTML no lleva sus imágenes,
    y otra versión del programa podría repartir los bloques de otra forma.
    """

    datos_documento: bytes
    documento: Documento
    estado: EstadoDocumento

    def __post_init__(self) -> None:
        if len(imagenes_de(self.documento)) != len(self.estado.imagenes):
            raise DatosNoValidos(M_("Las imágenes no corresponden al documento."))


def guardar_proyecto(
    proyecto: Proyecto | ProyectoDocumento | EstadoDibujo, ruta: Path
) -> None:
    """Guarda el proyecto sin dañar el archivo anterior si algo falla (OSError)."""
    escribir_seguro(ruta, escribir_proyecto(proyecto))


def escribir_proyecto(proyecto: Proyecto | ProyectoDocumento | EstadoDibujo) -> bytes:
    """Contenido del archivo del proyecto."""
    sin_original = isinstance(proyecto, EstadoDibujo)
    ocultos = isinstance(proyecto, EstadoGrafica | EstadoFigura) and hay_ocultos(proyecto)
    contenido = {
        "version": VERSION_IMAGEN, "estado": a_json(proyecto if sin_original else proyecto.estado)}
    entradas = {}
    if sin_original and not ocultos:
        quitar_marcas(contenido["estado"])
    if isinstance(proyecto, EstadoFigura):
        contenido["version"] = VERSION_FIGURA_VENTANA
        if proyecto.plano.ventana is None and not any(
            e.forma in _FORMAS_NUEVAS or "estilo" in e.campos for e in proyecto.elementos):
            contenido["version"] = VERSION_FIGURA
            del contenido["estado"]["plano"]["ventana"]
    elif isinstance(proyecto, EstadoEstadistica):
        contenido["version"] = VERSION_ESTADISTICA
    elif isinstance(proyecto, EstadoGrafica):
        contenido["version"] = VERSION_GEOMETRIA if proyecto.elementos else VERSION_VARIAS
        if not proyecto.elementos:
            del contenido["estado"]["elementos"]
        if contenido["version"] == VERSION_VARIAS and len(proyecto.funciones) == 1 and not (
            proyecto.regiones or ocultos) and proyecto.funciones[0].estilo is Estilo.CONTINUA:
            contenido["version"] = VERSION_GRAFICA
            estado = contenido["estado"]
            del estado["regiones"]
            estado["tramos"] = estado.pop("funciones")[0]["tramos"]
    elif isinstance(proyecto, ProyectoDocumento):
        documento = proyecto.documento
        guardado = ContenidoGuardado.desde_documento(documento)
        contenido["version"] = VERSION_FORMULAS if guardado.lleva_formulas else VERSION_DOCUMENTO
        contenido["contenido"] = a_json(guardado)
        entradas = {_ENTRADA_DOCUMENTO: proyecto.datos_documento} | {
            _ENTRADA_IMAGEN_DOCUMENTO.format(numero): imagen.datos
            for numero, imagen in enumerate(imagenes_de(documento), 1)}
    else:
        entradas = {_ENTRADA_IMAGEN: proyecto.datos_imagen}
        contenido["version"] = _version_imagen(proyecto.estado)
        for campo, (version, _) in _DESDE_VERSION.items():
            if contenido["version"] < version:
                del contenido["estado"][campo]
    if not isinstance(proyecto, ProyectoDocumento):
        if ocultos:
            contenido |= {"version": VERSION_OCULTOS, "version_base": contenido["version"]}
        elif contenido["estado"]["hojas"] is None:
            del contenido["estado"]["hojas"]
        else:
            contenido |= {"version": VERSION_HOJAS, "version_base": contenido["version"]}
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr(_ENTRADA_JSON, json.dumps(contenido, ensure_ascii=False, indent=1))
        for nombre, datos in entradas.items():
            archivo.writestr(nombre, datos)
    return memoria.getvalue()


def _version_imagen(estado: EstadoProyecto) -> int:
    if estado.ampliacion is not None:
        return VERSION_AMPLIACION
    if Path(estado.nombre_imagen).suffix.lower() in EXTENSIONES_VECTORIALES:
        return VERSION_DIBUJO
    if estado.regiones:
        return VERSION_REGIONES
    return VERSION_ROTULOS if estado.rotulos else VERSION_IMAGEN


def abrir_proyecto(ruta: Path) -> Proyecto | ProyectoDocumento | EstadoDibujo:
    """Lee y valida un proyecto. Lanza `ProyectoNoValido`."""
    try:
        datos = ruta.read_bytes()
    except OSError as error:
        raise ProyectoNoValido(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error
    return leer_proyecto(datos, ruta.name)


def leer_proyecto(datos: bytes, nombre: str) -> Proyecto | ProyectoDocumento | EstadoDibujo:
    """Como `abrir_proyecto`, con el contenido del archivo; `nombre` es para los mensajes."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as archivo:
            contenido = json.loads(archivo.read(_ENTRADA_JSON).decode("utf-8"))
            entradas = {n: archivo.read(n) for n in archivo.namelist() if n != _ENTRADA_JSON}
    except (zipfile.BadZipFile, zlib.error, KeyError, EOFError, ValueError, RuntimeError) as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado o no es un proyecto de ImaBraille. "
            "Pruebe con una copia anterior o abra de nuevo el archivo original.",
            nombre=nombre)) from error
    version = contenido.get("version") if isinstance(contenido, dict) else None
    if type(version) is not int or version < 1:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado: no indica una versión de proyecto válida. "
            "Pruebe con una copia anterior.", nombre=nombre))
    if version not in _VERSIONES:
        raise ProyectoNoValido(M_(
            "«{nombre}» se guardó con una versión más nueva de ImaBraille. "
            "Actualice el programa para abrirlo.", nombre=nombre))
    try:
        estado = contenido.get("estado")
        con_ocultos = version == VERSION_OCULTOS
        if version in (VERSION_HOJAS, VERSION_OCULTOS):
            version = contenido.get("version_base")
            if type(version) is not int or version not in _VERSIONES or version in (
                VERSION_DOCUMENTO, VERSION_HOJAS, VERSION_OCULTOS, VERSION_FORMULAS):
                raise DatosNoValidos(M_("Valor no válido en «{nombre}».", nombre="version_base"))
        elif version not in (VERSION_DOCUMENTO, VERSION_FORMULAS) and isinstance(estado, dict):
            estado = {**estado, "hojas": None}
        if version in (VERSION_GRAFICA, VERSION_VARIAS) and isinstance(estado, dict):
            estado = {**estado, "elementos": []}
        if version == VERSION_GRAFICA and isinstance(estado, dict) and "tramos" in estado:
            funcion = {"tramos": estado.pop("tramos"), "estilo": Estilo.CONTINUA.value}
            estado = {**estado, "funciones": [funcion], "regiones": []}
        if isinstance(estado, dict) and not con_ocultos:
            estado = poner_marcas(estado)
        if version in (VERSION_GRAFICA, VERSION_VARIAS, VERSION_GEOMETRIA):
            return desde_json(EstadoGrafica, estado)
        plano = estado.get("plano") if isinstance(estado, dict) else None
        if version == VERSION_FIGURA and isinstance(plano, dict):
            estado = {**estado, "plano": {**plano, "ventana": None}}
        if version in (VERSION_FIGURA, VERSION_FIGURA_VENTANA):
            return desde_json(EstadoFigura, estado)
        if version == VERSION_ESTADISTICA:
            return desde_json(EstadoEstadistica, estado)
        if version in (VERSION_DOCUMENTO, VERSION_FORMULAS):
            return _leer_documento(contenido, entradas)
        if isinstance(estado, dict):
            estado = estado | {
                campo: vacio for campo, (desde, vacio) in _DESDE_VERSION.items() if version < desde}
        return Proyecto(entradas[_ENTRADA_IMAGEN], desde_json(EstadoProyecto, estado))
    except KeyError as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado: le falta «{falta}». Pruebe con una copia anterior.",
            nombre=nombre, falta=error.args[0])) from error
    except DatosNoValidos as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» tiene datos no válidos. {error}", nombre=nombre, error=error)) from error


def _leer_documento(contenido: dict, entradas: dict[str, bytes]) -> ProyectoDocumento:
    """Lanza `DatosNoValidos`, o `KeyError` si falta un archivo en el ZIP."""
    guardado = desde_json(ContenidoGuardado, contenido.get("contenido"))
    documento = guardado.a_documento(
        lambda numero: entradas[_ENTRADA_IMAGEN_DOCUMENTO.format(numero)])
    return ProyectoDocumento(
        entradas[_ENTRADA_DOCUMENTO], documento,
        desde_json(EstadoDocumento, contenido.get("estado")))
