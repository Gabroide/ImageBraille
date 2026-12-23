"""Últimas opciones e impresora usadas, en `%APPDATA%/ImaBraille`."""

import json
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from imabraille.i18n import IDIOMAS, M_, SISTEMA
from imabraille.impresion.modelos import MODELO_PREDETERMINADO, Encuadernacion, buscar_modelo
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.apariencia import Apariencia
from imabraille.nucleo.braille.ocho_puntos import CELDAS_MAX, CELDAS_MIN, CELDAS_PREDETERMINADAS
from imabraille.nucleo.braille.tablas import IGUAL_QUE_TABLA, Tabla
from imabraille.nucleo.filtros import OpcionesFiltro
from imabraille.nucleo.funciones.textos import Escritura
from imabraille.nucleo.legibilidad.perfiles import PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.pagina import Pagina
from imabraille.nucleo.preproceso import OpcionesPreproceso
from imabraille.nucleo.rotulos.ocr import IDIOMA_PREDETERMINADO
from imabraille.nucleo.serializacion import a_json, desde_json, escribir_seguro
from imabraille.nucleo.sonido.opciones import OpcionesSonido

VERSION = 1
MESES_MAX = 120


class TipoCanal(Enum):
    """Por dónde se envía el trabajo."""

    COLA = "cola"
    RED = "red"
    ARCHIVO = "archivo"


@dataclass(frozen=True)
class OpcionesImpresion:
    """Últimos valores del diálogo de imprimir (las copias no se recuerdan)."""

    canal: TipoCanal = TipoCanal.COLA
    cola: str = ""
    equipo: str = ""
    puerto: int = 9100
    impactos: int = 1
    doble_cara: bool = False  # solo el texto
    numerar: bool = False
    modelo: str = MODELO_PREDETERMINADO  # el último elegido; vale para colas sin modelo propio
    encuadernacion: Encuadernacion = Encuadernacion.NORMAL  # solo el texto
    modelos_cola: dict[str, str] = field(default_factory=dict)  # cola de Windows → modelo

    def __post_init__(self) -> None:
        for clave in (self.modelo, *self.modelos_cola.values()):
            buscar_modelo(clave)
        if not 0 < self.puerto < 65536:
            raise ValueError(M_("El puerto debe estar entre 1 y 65535."))
        if not 1 <= self.impactos <= 3:
            raise ValueError(M_("Los impactos por punto deben estar entre 1 y 3."))

    def modelo_de(self, cola: str) -> str:
        """Modelo recordado para esa cola, o el último elegido."""
        return self.modelos_cola.get(cola, self.modelo)


@dataclass(frozen=True)
class OpcionesRotulos:
    """Si se busca texto al abrir una imagen, y en qué idioma."""

    buscar: bool = True
    idioma: str = IDIOMA_PREDETERMINADO


@dataclass(frozen=True)
class OpcionesIdioma:
    """Idioma de la interfaz, el de los textos que se imprimen y la tabla de los trabajos nuevos."""

    interfaz: str = SISTEMA
    contenidos: str = IGUAL_QUE_TABLA
    tabla: Tabla = Tabla.ESPANOL

    def __post_init__(self) -> None:
        if self.interfaz not in (SISTEMA, *IDIOMAS):
            raise ValueError(
                M_("Idioma de la interfaz desconocido: «{interfaz}».", interfaz=self.interfaz))
        if self.contenidos not in (IGUAL_QUE_TABLA, *IDIOMAS):
            raise ValueError(
                M_("Idioma de los textos desconocido: «{contenidos}».", contenidos=self.contenidos))


@dataclass(frozen=True)
class OpcionesBiblioteca:
    """Carpeta de la biblioteca del centro, vacía si no se ha elegido, y quién guarda en ella."""

    carpeta: str = ""
    autor: str = ""


@dataclass(frozen=True)
class OpcionesRegistro:
    """Registro de impresiones: si guarda copias exactas y hasta cuándo se conserva."""

    copias: bool = True
    por_curso: bool = True  # al empezar un curso se borra lo de los anteriores
    meses: int = 12  # si no es por curso

    def __post_init__(self) -> None:
        if not 1 <= self.meses <= MESES_MAX:
            raise ValueError(
                M_("El registro se conserva entre 1 y {maximo} meses.", maximo=MESES_MAX))

    @property
    def conservar(self) -> int | None:
        """Meses que se conserva, o None si es lo del curso."""
        return None if self.por_curso else self.meses


@dataclass(frozen=True)
class Configuracion:
    """Opciones con las que se abre el programa."""

    pagina: Pagina = field(default_factory=lambda: Pagina.desde_formato("A4"))
    preproceso: OpcionesPreproceso = field(default_factory=OpcionesPreproceso)
    filtro: OpcionesFiltro = field(default_factory=OpcionesFiltro)
    impresion: OpcionesImpresion = field(default_factory=OpcionesImpresion)
    apariencia: Apariencia = field(default_factory=Apariencia)
    formulas: Escritura = Escritura.PALABRAS
    rotulos: OpcionesRotulos = field(default_factory=OpcionesRotulos)
    sonido: OpcionesSonido = field(default_factory=OpcionesSonido)
    celdas_linea: int = CELDAS_PREDETERMINADAS  # de la línea braille
    tinta: AjustesTinta = field(default_factory=AjustesTinta)
    idiomas: OpcionesIdioma = field(default_factory=OpcionesIdioma)
    perfil: str = PERFIL_PREDETERMINADO  # de lector, para la revisión de legibilidad
    microcapsulado: AjustesMicrocapsulado = field(default_factory=AjustesMicrocapsulado)
    biblioteca: OpcionesBiblioteca = field(default_factory=OpcionesBiblioteca)
    registro: OpcionesRegistro = field(default_factory=OpcionesRegistro)

    def __post_init__(self) -> None:
        if self.perfil not in PERFILES:
            raise ValueError(M_("Perfil de lector desconocido: «{perfil}».", perfil=self.perfil))
        if not CELDAS_MIN <= self.celdas_linea <= CELDAS_MAX:
            raise ValueError(
                M_("La línea braille debe tener entre {minimo} y {maximo} celdas.",
                   minimo=CELDAS_MIN, maximo=CELDAS_MAX))


def ruta_configuracion() -> Path:
    """Archivo de configuración del usuario."""
    base = os.environ.get("APPDATA")
    carpeta = Path(base) if base else Path.home() / "AppData" / "Roaming"
    return carpeta / "ImaBraille" / "configuracion.json"


def ruta_registro() -> Path:
    """Archivo con los detalles de los errores."""
    return ruta_configuracion().with_name("registro.txt")


def cargar_configuracion(ruta: Path) -> Configuracion:
    """Configuración guardada, o la predeterminada si falta o no es válida."""
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
        if not isinstance(contenido, dict) or contenido.get("version") != VERSION:
            return Configuracion()
        datos = contenido.get("configuracion")
        if isinstance(datos, dict):  # los archivos antiguos no tienen estos campos
            datos.setdefault("apariencia", a_json(Apariencia()))
            datos.setdefault("formulas", a_json(Escritura.PALABRAS))
            datos.setdefault("rotulos", a_json(OpcionesRotulos()))
            datos.setdefault("sonido", a_json(OpcionesSonido()))
            datos.setdefault("celdas_linea", CELDAS_PREDETERMINADAS)
            if isinstance(impresion := datos.get("impresion"), dict):
                impresion.setdefault("doble_cara", False)
                impresion.setdefault("numerar", False)
                for campo in ("modelo", "encuadernacion", "modelos_cola"):
                    impresion.setdefault(campo, a_json(getattr(OpcionesImpresion(), campo)))
            datos.setdefault("tinta", a_json(AjustesTinta()))
            if isinstance(tinta := datos["tinta"], dict) and "calibracion" in tinta:
                medida = tinta.pop("calibracion")  # antes solo había la de la Everest-D
                tinta["calibraciones"] = {} if medida is None else {MODELO_PREDETERMINADO: medida}
            datos.setdefault("idiomas", a_json(OpcionesIdioma()))
            datos.setdefault("perfil", PERFIL_PREDETERMINADO)
            datos.setdefault("microcapsulado", a_json(AjustesMicrocapsulado()))
            datos.setdefault("biblioteca", a_json(OpcionesBiblioteca()))
            datos.setdefault("registro", a_json(OpcionesRegistro()))
            if isinstance(registro := datos["registro"], dict):  # antes solo había meses
                registro.setdefault("por_curso", registro.get("meses") == OpcionesRegistro().meses)
        return desde_json(Configuracion, datos)
    except (OSError, ValueError):
        return Configuracion()


def guardar_configuracion(configuracion: Configuracion, ruta: Path) -> None:
    """Guarda la configuración y crea la carpeta si hace falta (OSError si no se puede)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    contenido = {"version": VERSION, "configuracion": a_json(configuracion)}
    texto = json.dumps(contenido, ensure_ascii=False, indent=1)
    escribir_seguro(ruta, texto.encode("utf-8"))
