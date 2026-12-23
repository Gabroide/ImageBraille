"""Metadatos de una entrada de la biblioteca. No guardan nada del alumnado."""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from imabraille.i18n import IDIOMAS, M_, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.comparacion import sin_tildes
from imabraille.nucleo.legibilidad.perfiles import PERFIL_PREDETERMINADO, PERFILES
from imabraille.nucleo.serializacion import DatosNoValidos, a_json, desde_json

ESQUEMA = 1
MAX_ETIQUETAS = 20
MAXIMOS = {
    "titulo": 120, "descripcion": 1000, "asignatura": 80, "curso": 80, "tema": 80, "autor": 80}
_MAX_ETIQUETA = 40


class ErrorBiblioteca(ValueError):
    """No se puede usar la biblioteca o una de sus entradas; el mensaje es para el usuario."""


class TipoEntrada(Enum):
    """Qué trabajo guarda la entrada."""

    PROYECTO = "proyecto"
    FICHA = "ficha"


def _limpio(texto: str, maximo: int) -> str:
    limpio = " ".join(texto.split())
    if len(limpio) > maximo:
        raise ErrorBiblioteca(M_(
            "Hay un texto de {largo} caracteres y caben {maximo}. Acórtelo.",
            largo=len(limpio), maximo=maximo))
    return limpio


@dataclass(frozen=True)
class DatosEntrada:
    """Lo que escribe el docente. `legibilidad` es la puntuación, de 0 a 100, si se conoce."""

    titulo: str
    descripcion: str = ""
    asignatura: str = ""
    curso: str = ""
    tema: str = ""
    etiquetas: tuple[str, ...] = ()
    autor: str = ""
    idioma: str = "es"
    tabla: Tabla = Tabla.ESPANOL
    perfil: str = PERFIL_PREDETERMINADO
    legibilidad: int | None = None

    def __post_init__(self) -> None:
        for campo, maximo in MAXIMOS.items():
            object.__setattr__(self, campo, _limpio(getattr(self, campo), maximo))
        if not self.titulo:
            raise ErrorBiblioteca(M_("Escriba el título."))
        distintas: dict[str, str] = {}
        for etiqueta in filter(None, (_limpio(e, _MAX_ETIQUETA) for e in self.etiquetas)):
            distintas.setdefault(sin_tildes(etiqueta), etiqueta)
        if len(distintas) > MAX_ETIQUETAS:
            raise ErrorBiblioteca(M_("Caben {maximo} etiquetas como mucho.", maximo=MAX_ETIQUETAS))
        object.__setattr__(self, "etiquetas", tuple(distintas.values()))
        if self.idioma not in IDIOMAS:
            raise ErrorBiblioteca(M_("Idioma desconocido: «{idioma}».", idioma=self.idioma))
        if self.perfil not in PERFILES:
            raise ErrorBiblioteca(
                M_("Perfil de lector desconocido: «{perfil}».", perfil=self.perfil))
        if self.legibilidad is not None and not 0 <= self.legibilidad <= 100:
            raise ErrorBiblioteca(M_("La legibilidad debe estar entre 0 y 100."))


def es_id(texto: str) -> bool:
    """Si es un UUID escrito como los de la biblioteca. Protege las rutas que se forman con él."""
    try:
        return str(uuid.UUID(texto)) == texto
    except ValueError:
        return False


@dataclass(frozen=True)
class Entrada:
    """Una versión de un trabajo. No cambia: al editarla se crea otra que apunta a la `anterior`."""

    id: str
    tipo: TipoEntrada
    datos: DatosEntrada
    fecha: str  # ISO, con zona horaria
    version: int = 1
    anterior: str | None = None

    def __post_init__(self) -> None:
        if not es_id(self.id) or not (self.anterior is None or es_id(self.anterior)):
            raise ErrorBiblioteca(M_("El identificador de la entrada no es válido."))
        if self.version < 1 or (self.version == 1) != (self.anterior is None):
            raise ErrorBiblioteca(M_("La versión de la entrada no es válida."))
        try:
            con_zona = self.momento.tzinfo is not None
        except ValueError:
            con_zona = False
        if not con_zona:
            raise ErrorBiblioteca(M_("La fecha de la entrada no es válida."))

    @property
    def momento(self) -> datetime:
        """La fecha, para ordenar o escribirla."""
        return datetime.fromisoformat(self.fecha)


def escribir_entrada(entrada: Entrada) -> bytes:
    """Contenido de `entrada.json`."""
    contenido = {"esquema": ESQUEMA, "entrada": a_json(entrada)}
    return json.dumps(contenido, ensure_ascii=False, indent=1).encode("utf-8")


def leer_entrada(datos: bytes, id_: str) -> Entrada:
    """Lee y valida `entrada.json`. `id_` es el nombre de su carpeta. Lanza `ErrorBiblioteca`."""
    try:
        contenido = json.loads(datos.decode("utf-8"))
        esquema = contenido.get("esquema") if isinstance(contenido, dict) else None
        if type(esquema) is int and esquema > ESQUEMA:
            raise ErrorBiblioteca(M_(
                "La entrada «{id}» se guardó con una versión más nueva de ImaBraille. "
                "Actualice el programa para usarla.", id=id_))
        if esquema != ESQUEMA:
            raise DatosNoValidos(M_("Valor no válido en «{nombre}».", nombre="esquema"))
        entrada = desde_json(Entrada, contenido.get("entrada"))
        if entrada.id != id_:
            raise DatosNoValidos(M_("El identificador de la entrada no es válido."))
        return entrada
    except ErrorBiblioteca:
        raise
    except (ValueError, RecursionError) as error:  # también los de JSON y UTF-8
        frases = [M_("La entrada «{id}» de la biblioteca está dañada.", id=id_)]
        if isinstance(error, DatosNoValidos):
            frases += error.args
        raise ErrorBiblioteca(unir(frases)) from error
