"""Proyectos `.imabraille`: ZIP con un JSON con el trabajo hecho y el archivo original.

La versión 1 guarda una imagen; la 2, un documento con sus imágenes; la 3, una gráfica, sin
archivo original; la 4, una gráfica con varias funciones, regiones u otro estilo de línea. La 5,
una imagen con rótulos; la 6, con tramas o nombres de regiones. La 7, una figura geométrica, y la
8, un gráfico estadístico, sin archivo original. Cada una se guarda solo si hace falta; si no, la anterior.
"""

import io
import json
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.conversion_documento import EstadoDocumento, imagenes_de
from imabraille.nucleo.edicion import comprobar_puntos
from imabraille.nucleo.errores import explicar_archivo
from imabraille.nucleo.estadistica.estado import EstadoEstadistica
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.funciones.estado import EstadoGrafica
from imabraille.nucleo.funciones.modelo import Estilo
from imabraille.nucleo.geometria.estado import EstadoFigura
from imabraille.nucleo.imagen import decodificar_imagen
from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento,
    Documento,
    Elemento_lista,
    Imagen,
    Parrafo,
    Titulo,
)
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.proceso import Proceso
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
_VERSIONES = (
    VERSION_IMAGEN, VERSION_DOCUMENTO, VERSION_GRAFICA, VERSION_VARIAS, VERSION_ROTULOS,
    VERSION_REGIONES, VERSION_FIGURA, VERSION_ESTADISTICA)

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

    def __post_init__(self) -> None:
        comprobar_puntos(self.borrados | self.anadidos, self.pagina)


@dataclass(frozen=True)
class Proyecto:
    """Imagen original, tal como estaba en su archivo, y estado del trabajo."""

    datos_imagen: bytes
    estado: EstadoProyecto

    def crear_proceso(self) -> Proceso:
        """Proceso con la imagen, sus rótulos, sus tramas y la edición manual. Lanza `ImagenNoValida`."""
        imagen = decodificar_imagen(self.datos_imagen, self.estado.nombre_imagen)
        proceso = Proceso(imagen, self.estado.pagina)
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


@dataclass(frozen=True)
class _BloqueGuardado:
    """`texto` es el texto alternativo en las imágenes; `nivel`, 0 si no hay niveles."""

    tipo: str
    nivel: int
    texto: str

    @classmethod
    def desde_bloque(cls, bloque: BloqueDocumento) -> "_BloqueGuardado":
        match bloque:
            case Titulo(nivel, texto):
                return cls("titulo", nivel, texto)
            case Elemento_lista(nivel, texto):
                return cls("lista", nivel, texto)
            case Imagen():
                return cls("imagen", 0, bloque.texto_alternativo)
        return cls("parrafo", 0, bloque.texto)


@dataclass(frozen=True)
class _ContenidoGuardado:
    titulo: str
    bloques: tuple[_BloqueGuardado, ...]
    avisos: tuple[str, ...]


def guardar_proyecto(
    proyecto: Proyecto | ProyectoDocumento | EstadoDibujo, ruta: Path
) -> None:
    """Guarda el proyecto sin dañar el archivo anterior si algo falla (OSError)."""
    sin_original = isinstance(proyecto, EstadoDibujo)
    contenido = {
        "version": VERSION_IMAGEN, "estado": a_json(proyecto if sin_original else proyecto.estado)}
    entradas = {}
    if isinstance(proyecto, EstadoFigura):
        contenido["version"] = VERSION_FIGURA
    elif isinstance(proyecto, EstadoEstadistica):
        contenido["version"] = VERSION_ESTADISTICA
    elif isinstance(proyecto, EstadoGrafica):
        contenido["version"] = VERSION_VARIAS
        if len(proyecto.funciones) == 1 and not proyecto.regiones and (
            proyecto.funciones[0].estilo is Estilo.CONTINUA
        ):
            contenido["version"] = VERSION_GRAFICA
            estado = contenido["estado"]
            del estado["regiones"]
            estado["tramos"] = estado.pop("funciones")[0]["tramos"]
    elif isinstance(proyecto, ProyectoDocumento):
        documento = proyecto.documento
        contenido["version"] = VERSION_DOCUMENTO
        contenido["contenido"] = a_json(_ContenidoGuardado(
            documento.titulo, tuple(map(_BloqueGuardado.desde_bloque, documento.bloques)),
            tuple(documento.avisos)))
        entradas = {_ENTRADA_DOCUMENTO: proyecto.datos_documento} | {
            _ENTRADA_IMAGEN_DOCUMENTO.format(numero): imagen.datos
            for numero, imagen in enumerate(imagenes_de(documento), 1)}
    else:
        entradas = {_ENTRADA_IMAGEN: proyecto.datos_imagen}
        if proyecto.estado.regiones:
            contenido["version"] = VERSION_REGIONES
        else:
            del contenido["estado"]["regiones"]
            if proyecto.estado.rotulos:
                contenido["version"] = VERSION_ROTULOS
            else:
                del contenido["estado"]["rotulos"]
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr(_ENTRADA_JSON, json.dumps(contenido, ensure_ascii=False, indent=1))
        for nombre, datos in entradas.items():
            archivo.writestr(nombre, datos)
    escribir_seguro(ruta, memoria.getvalue())


def abrir_proyecto(ruta: Path) -> Proyecto | ProyectoDocumento | EstadoDibujo:
    """Lee y valida un proyecto. Lanza `ProyectoNoValido`."""
    try:
        with zipfile.ZipFile(ruta) as archivo:
            contenido = json.loads(archivo.read(_ENTRADA_JSON).decode("utf-8"))
            entradas = {n: archivo.read(n) for n in archivo.namelist() if n != _ENTRADA_JSON}
    except OSError as error:
        raise ProyectoNoValido(M_(
            "No se puede leer «{ruta}». {causa}", ruta=ruta, causa=explicar_archivo(error),
        )) from error
    except (zipfile.BadZipFile, zlib.error, KeyError, EOFError, ValueError, RuntimeError) as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado o no es un proyecto de ImaBraille. "
            "Pruebe con una copia anterior o abra de nuevo el archivo original.",
            nombre=ruta.name)) from error
    version = contenido.get("version") if isinstance(contenido, dict) else None
    if type(version) is not int or version < 1:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado: no indica una versión de proyecto válida. "
            "Pruebe con una copia anterior.", nombre=ruta.name))
    if version not in _VERSIONES:
        raise ProyectoNoValido(M_(
            "«{nombre}» se guardó con una versión más nueva de ImaBraille. "
            "Actualice el programa para abrirlo.", nombre=ruta.name))
    try:
        estado = contenido.get("estado")
        if version == VERSION_GRAFICA and isinstance(estado, dict) and "tramos" in estado:
            funcion = {"tramos": estado.pop("tramos"), "estilo": Estilo.CONTINUA.value}
            estado = {**estado, "funciones": [funcion], "regiones": []}
        if version in (VERSION_GRAFICA, VERSION_VARIAS):
            return desde_json(EstadoGrafica, estado)
        if version == VERSION_FIGURA:
            return desde_json(EstadoFigura, estado)
        if version == VERSION_ESTADISTICA:
            return desde_json(EstadoEstadistica, estado)
        if version == VERSION_DOCUMENTO:
            return _leer_documento(contenido, entradas)
        if isinstance(estado, dict):
            if version == VERSION_IMAGEN:
                estado = {**estado, "rotulos": []}
            if version != VERSION_REGIONES:
                estado = {**estado, "regiones": []}
        return Proyecto(entradas[_ENTRADA_IMAGEN], desde_json(EstadoProyecto, estado))
    except KeyError as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» está dañado: le falta «{falta}». Pruebe con una copia anterior.",
            nombre=ruta.name, falta=error.args[0])) from error
    except DatosNoValidos as error:
        raise ProyectoNoValido(M_(
            "«{nombre}» tiene datos no válidos. {error}", nombre=ruta.name, error=error)) from error


def _leer_documento(contenido: dict, entradas: dict[str, bytes]) -> ProyectoDocumento:
    """Lanza `DatosNoValidos`, o `KeyError` si falta un archivo en el ZIP."""
    guardado = desde_json(_ContenidoGuardado, contenido.get("contenido"))
    bloques: list[BloqueDocumento] = []
    imagenes = 0
    for bloque in guardado.bloques:
        match bloque.tipo:
            case "titulo":
                bloques.append(Titulo(bloque.nivel, bloque.texto))
            case "lista":
                bloques.append(Elemento_lista(bloque.nivel, bloque.texto))
            case "parrafo":
                bloques.append(Parrafo(bloque.texto))
            case "imagen":
                imagenes += 1
                datos = entradas[_ENTRADA_IMAGEN_DOCUMENTO.format(imagenes)]
                bloques.append(Imagen(datos, bloque.texto))
            case _:
                raise DatosNoValidos(M_("Bloque desconocido: «{tipo}».", tipo=bloque.tipo))
    return ProyectoDocumento(
        entradas[_ENTRADA_DOCUMENTO],
        Documento(guardado.titulo, bloques, list(guardado.avisos)),
        desde_json(EstadoDocumento, contenido.get("estado")))
