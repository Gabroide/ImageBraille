"""Traducción de la interfaz y de los textos que se imprimen, con catálogos de gettext.

Si falta un catálogo o una cadena, queda el texto original, en castellano.
"""

import ctypes
import gettext as _gettext
import sys
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

CARPETA = Path(__file__).resolve().parents[1] / "locale"
DOMINIO = "imabraille"
ORIGINAL = "es"
SISTEMA = "sistema"
# Identificadores de idioma principal de Windows, sin la variante del país.
_IDIOMAS_WINDOWS = {0x0A: "es", 0x03: "ca", 0x2D: "eu", 0x56: "gl"}


def N_(mensaje: str) -> str:  # noqa: N802 - es el nombre habitual en gettext
    """Marca un texto para extraerlo, sin traducirlo todavía."""
    return mensaje


IDIOMAS = {
    "es": N_("Castellano"), "ca": N_("Catalán"), "eu": N_("Euskera"), "gl": N_("Gallego")}


class Contenido:
    """Traductor de los textos que se imprimen. Se obtiene con `contenido(idioma)`."""

    def __init__(self, idioma: str, carpeta: Path = CARPETA) -> None:
        self.idioma = idioma
        self._catalogo = _cargar(idioma, carpeta)

    def t(self, mensaje: str) -> str:
        """Traducción del texto, con sus marcadores sin rellenar."""
        return self._catalogo.gettext(mensaje)

    def nt(self, singular: str, plural: str, n: int) -> str:
        """Traducción en la forma que pide la cantidad `n`."""
        return self._catalogo.ngettext(singular, plural, n)


def _cargar(idioma: str, carpeta: Path) -> _gettext.NullTranslations:
    if idioma not in IDIOMAS:
        raise ValueError(f"Idioma desconocido: «{idioma}».")
    try:
        return _gettext.translation(DOMINIO, carpeta, [idioma])
    except (OSError, ValueError, UnicodeDecodeError):  # falta el catálogo o está dañado
        return _gettext.NullTranslations()


@lru_cache
def contenido(idioma: str) -> Contenido:
    """Traductor de contenidos a uno de los `IDIOMAS`."""
    return Contenido(idioma)


CASTELLANO = contenido(ORIGINAL)


class Mensaje(str):
    """Texto del núcleo, en castellano, que recuerda cómo se formó para poder traducirlo entero.

    Se crea con `M_`, `MN_` o `unir` y la interfaz lo muestra con `traducir`. Al componerlo con
    otros textos (f-string, `+`, `join`) deja de poder traducirse: para eso están los datos de
    `M_` y `unir`. Un dato puede ser otro mensaje, un error o una función que da el texto en el
    `Contenido` que recibe.
    """

    _formas: tuple[str, ...]
    _n: int
    _datos: dict[str, object]
    _mayuscula: bool

    def __new__(
        cls, formas: tuple[str, ...], n: int, datos: dict[str, object], mayuscula: bool = False
    ) -> "Mensaje":
        # Las excepciones se guardan como texto: `str` conserva su `Mensaje`.
        datos = {
            clave: str(dato) if isinstance(dato, BaseException) else dato
            for clave, dato in datos.items()}
        nuevo = super().__new__(cls, _componer(CASTELLANO, formas, n, datos, mayuscula))
        nuevo._formas, nuevo._n, nuevo._datos, nuevo._mayuscula = formas, n, datos, mayuscula
        return nuevo

    def __str__(self) -> str:
        return self  # para que `str(error)` no pierda la traducción

    def __reduce__(self) -> tuple[object, ...]:
        return Mensaje, (self._formas, self._n, self._datos, self._mayuscula)

    def en(self, idioma: Contenido) -> str:
        """El texto y los datos que también son mensajes, en otro idioma."""
        return _componer(idioma, self._formas, self._n, self._datos, self._mayuscula)

    def con_mayuscula(self) -> "Mensaje":
        """El mismo mensaje con la primera letra en mayúscula, en cualquier idioma."""
        return Mensaje(self._formas, self._n, self._datos, True)

    def sustituir(self, viejo: str, nuevo: str) -> "Mensaje":
        """El mismo mensaje con `nuevo` en lugar de `viejo` en sus datos."""
        datos = {
            clave: dato.sustituir(viejo, nuevo) if isinstance(dato, Mensaje)
            else str(dato).replace(viejo, nuevo) if isinstance(dato, str | Path) else dato
            for clave, dato in self._datos.items()}
        return Mensaje(self._formas, self._n, datos, self._mayuscula)


def _componer(
    idioma: Contenido, formas: tuple[str, ...], n: int, datos: dict[str, object], mayuscula: bool
) -> str:
    if not formas[0]:  # el catálogo traduce el texto vacío por su cabecera
        return ""
    plantilla = idioma.t(formas[0]) if len(formas) == 1 else idioma.nt(formas[0], formas[1], n)
    if datos:
        plantilla = plantilla.format(**{
            clave: _dato_en(idioma, dato) for clave, dato in datos.items()})
    return plantilla[:1].upper() + plantilla[1:] if mayuscula else plantilla


def _dato_en(idioma: Contenido, dato: object) -> object:
    if callable(dato):
        dato = dato(idioma)
    return dato.en(idioma) if isinstance(dato, Mensaje) else dato


def M_(mensaje: str, /, **datos: object) -> Mensaje:  # noqa: N802 - como `N_`
    """Marca un texto del núcleo y le pone los datos; se traduce después, al mostrarlo."""
    return Mensaje((mensaje,), 1, datos)


def MN_(singular: str, plural: str, n: int, /, **datos: object) -> Mensaje:  # noqa: N802
    """Como `M_`, en la forma que pide la cantidad `n`, que es también un dato."""
    return Mensaje((singular, plural), n, {"n": n, **datos})


def unir(partes: Iterable[object], separador: str = " ") -> Mensaje:
    """Une textos y mensajes sin que dejen de poder traducirse."""
    datos = {f"p{i}": parte for i, parte in enumerate(partes)}
    separador = separador.replace("{", "{{").replace("}", "}}")
    return Mensaje((separador.join(f"{{{clave}}}" for clave in datos),), 1, datos)

_interfaz: _gettext.NullTranslations = _gettext.NullTranslations()
_idioma_interfaz = ORIGINAL


def activar(idioma: str) -> None:
    """Pone el idioma de la interfaz, o el de Windows con `SISTEMA`.

    Hay que llamarla antes de importar la interfaz, que traduce textos al cargarse.
    """
    global _interfaz, _idioma_interfaz
    _idioma_interfaz = codigo_de(idioma)
    _interfaz = _cargar(_idioma_interfaz, CARPETA)


def idioma_interfaz() -> str:
    """Código del idioma activo en la interfaz."""
    return _idioma_interfaz


def interfaz() -> Contenido:
    """Traductor de la interfaz, para pasarlo al núcleo cuando redacta textos para la pantalla."""
    return contenido(_idioma_interfaz)


def traducir(texto: object) -> str:
    """Texto o error para la pantalla: si nació en el núcleo, en el idioma de la interfaz."""
    escrito = str(texto)
    return escrito.en(interfaz()) if isinstance(escrito, Mensaje) else escrito


def codigo_de(idioma: str) -> str:
    """El mismo idioma, o el de Windows si es `SISTEMA`."""
    return idioma_del_sistema() if idioma == SISTEMA else idioma


def carpeta_programa() -> Path:
    """Carpeta del programa, donde están los manuales: la del ejecutable o la del repositorio."""
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else CARPETA.parent


def ruta_manual(idioma: str, carpeta: Path) -> Path:
    """Manual en ese idioma (`MANUAL.ca.md`…) o, si no lo hay, el castellano (`MANUAL.md`)."""
    traducido = carpeta / f"MANUAL.{idioma}.md"
    return traducido if idioma != ORIGINAL and traducido.is_file() else carpeta / "MANUAL.md"


def idioma_del_sistema() -> str:
    """Idioma de Windows si es uno de los `IDIOMAS`; si no, castellano."""
    identificador = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    return _IDIOMAS_WINDOWS.get(identificador & 0x3FF, ORIGINAL)


def _(mensaje: str) -> str:
    """Texto de la interfaz en el idioma activo."""
    return _interfaz.gettext(mensaje)


def ngettext(singular: str, plural: str, n: int) -> str:
    """Texto de la interfaz en la forma que pide la cantidad `n`."""
    return _interfaz.ngettext(singular, plural, n)


def pgettext(contexto: str, mensaje: str) -> str:
    """Texto de la interfaz que es ambiguo sin su contexto."""
    return _interfaz.pgettext(contexto, mensaje)
