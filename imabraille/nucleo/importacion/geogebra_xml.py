"""Lectura segura de un `.ggb`: objetos de la construcción y vistas, todavía sin traducir."""

import io
import math
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from xml.parsers import expat

from imabraille.i18n import M_
from imabraille.nucleo.importacion.modelo import ErrorImportacion

MAX_XML = 50_000_000  # bytes, ya descomprimido
_ENTRADA = "geogebra.xml"


class SinSoporte(Exception):
    """El objeto no tiene equivalente en el programa."""


class _ConDtd(ValueError):
    """El XML declara un DTD, que puede llevar entidades externas o recursivas."""


@dataclass(frozen=True)
class Comando:
    """Comando de GeoGebra con sus entradas y los nombres de lo que crea, en orden."""

    nombre: str
    entradas: tuple[str, ...]
    salidas: tuple[str, ...]


@dataclass(frozen=True)
class Objeto:
    """Un `element` con la expresión y el comando que lo definen, si los tiene."""

    nombre: str
    tipo: str
    xml: ET.Element
    expresion: str = ""
    comando: Comando | None = None

    def atributo(self, parte: str, atributo: str, defecto: str = "") -> str:
        """Atributo de una de sus partes: `atributo("show", "object")`."""
        hallada = self.xml.find(parte)
        return defecto if hallada is None else hallada.get(atributo, defecto)

    def numero(self, parte: str, atributo: str) -> float:
        """NaN si falta o no es un número."""
        return _numero(self.atributo(parte, atributo))

    @property
    def con_nombre(self) -> bool:
        """Si GeoGebra escribe su nombre en el dibujo."""
        return self.atributo("show", "label") == "true"

    def en_vista(self, numero: int) -> bool:
        """Si está en la vista gráfica 1 o 2. `ev`: bit 0, falta en la 1; bit 1, está en la 2."""
        bits = self.atributo("show", "ev", "0")
        bits = int(bits) if bits.isdecimal() else 0
        return bool(bits & 2) if numero == 2 else not bits & 1

    def visible(self, casillas: Mapping[str, bool]) -> bool:
        """Con la casilla que lo muestra o lo oculta; otras condiciones no se evalúan."""
        condicion = self.atributo("condition", "showObject").replace(" ", "")
        cumple = casillas.get(condicion, True)
        if condicion[:1] in ("¬", "!"):
            cumple = not casillas.get(condicion[1:], False)
        return cumple and self.atributo("show", "object", "true") == "true"


@dataclass(frozen=True)
class Vista:
    """Vista gráfica: posición del origen y píxeles por unidad."""

    ancho: float
    alto: float
    x_cero: float
    y_cero: float
    escala_x: float
    escala_y: float
    ejes: bool

    @property
    def rango_x(self) -> tuple[float, float]:
        return -self.x_cero / self.escala_x, (self.ancho - self.x_cero) / self.escala_x

    @property
    def rango_y(self) -> tuple[float, float]:
        return (self.y_cero - self.alto) / self.escala_y, self.y_cero / self.escala_y

    def en_plano(self, px: float, py: float) -> tuple[float, float]:
        """Coordenadas de un punto de la pantalla."""
        return (px - self.x_cero) / self.escala_x, (self.y_cero - py) / self.escala_y


@dataclass(frozen=True)
class Construccion:
    """Objetos en su orden y vistas por su número; las que no tienen tamaño no salen."""

    objetos: tuple[Objeto, ...]
    vistas: dict[int, Vista]


def leer_construccion(datos: bytes, nombre: str) -> Construccion:
    """Lanza `ErrorImportacion`; `nombre` es el del archivo, para los mensajes."""
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as archivo, archivo.open(_ENTRADA) as entrada:
            xml = entrada.read(MAX_XML + 1)
        if len(xml) > MAX_XML:
            raise ErrorImportacion(M_("«{nombre}» es demasiado grande.", nombre=nombre))
        _rechazar_dtd(xml)
        raiz = ET.fromstring(xml)
    except ErrorImportacion:
        raise
    except _ConDtd as error:
        raise ErrorImportacion(M_(
            "«{nombre}» lleva declaraciones que un archivo de GeoGebra no usa, y no se abre por "
            "seguridad.", nombre=nombre)) from error
    except (
        zipfile.BadZipFile, zlib.error, KeyError, EOFError, RuntimeError, NotImplementedError,
        ET.ParseError, expat.ExpatError, ValueError, LookupError,
    ) as error:
        raise ErrorImportacion(M_(
            "«{nombre}» está dañado o no es un archivo de GeoGebra. Ábralo con GeoGebra y "
            "guárdelo otra vez.", nombre=nombre)) from error
    construccion = raiz.find("construction")
    vistas = {}
    for orden, xml_vista in enumerate(raiz.findall("euclidianView"), 1):
        vista = _vista(xml_vista)
        numero = xml_vista.find("viewNumber")
        numero = "" if numero is None else numero.get("viewNo", "")
        if vista is not None:
            vistas[int(numero) if numero.isdecimal() else orden] = vista
    return Construccion(() if construccion is None else _objetos(construccion), vistas)


def _rechazar_dtd(xml: bytes) -> None:
    def hallado(*_datos: object) -> None:
        raise _ConDtd

    lector = expat.ParserCreate()
    lector.StartDoctypeDeclHandler = hallado
    lector.Parse(xml, True)


def _objetos(construccion: ET.Element) -> tuple[Objeto, ...]:
    expresiones: dict[str, str] = {}
    comandos: dict[str, Comando] = {}
    objetos = []
    for hijo in construccion:
        if hijo.tag == "expression":
            expresiones[hijo.get("label", "")] = hijo.get("exp", "")
        elif hijo.tag == "command":
            comando = Comando(
                hijo.get("name", ""), _valores(hijo.find("input")), _valores(hijo.find("output")))
            comandos |= dict.fromkeys(filter(None, comando.salidas), comando)
        elif hijo.tag == "element":
            nombre = hijo.get("label", "")
            objetos.append(Objeto(
                nombre, hijo.get("type", ""), hijo, expresiones.get(nombre, ""),
                comandos.get(nombre)))
    return tuple(objetos)


def _valores(partes: ET.Element | None) -> tuple[str, ...]:
    """Valores de a0, a1… en su orden, aunque el archivo los dé en otro."""
    if partes is None:
        return ()
    return tuple(v for _, v in sorted(
        partes.attrib.items(), key=lambda p: int(p[0][1:]) if p[0][1:].isdecimal() else 0))


def _vista(xml: ET.Element) -> Vista | None:
    tamano, sistema = xml.find("size"), xml.find("coordSystem")
    if tamano is None or sistema is None:
        return None
    numeros = [_numero(tamano.get(a, "")) for a in ("width", "height")]
    numeros += [_numero(sistema.get(a, "")) for a in ("xZero", "yZero", "scale")]
    numeros.append(_numero(sistema.get("yscale", sistema.get("scale", ""))))
    if not all(map(math.isfinite, numeros)) or min(*numeros[:2], *numeros[4:]) <= 0:
        return None
    return Vista(*numeros, any(eje.get("show") == "true" for eje in xml.findall("axis")))


def _numero(texto: str) -> float:
    try:
        return float(texto)
    except ValueError:
        return math.nan
