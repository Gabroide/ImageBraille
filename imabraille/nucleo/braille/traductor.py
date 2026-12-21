"""Traducción entre texto y braille con la DLL de liblouis."""

import ctypes
import threading
from collections.abc import Callable, Iterable
from functools import cache
from pathlib import Path

from imabraille.i18n import M_
from imabraille.nucleo.braille.celdas import SALTO_LINEA, a_unicode
from imabraille.nucleo.braille.tablas import Tabla

CARPETA = Path(__file__).resolve().parents[3] / "vendor" / "liblouis"

# dotsIO | ucBrl: el braille entra y sale en Unicode.
_MODO = 4 | 64
_NIVEL_ERROR = 40000
_TIPO_AVISO = ctypes.WINFUNCTYPE(None, ctypes.c_int, ctypes.c_char_p)


class ErrorTraduccion(Exception):
    """No se puede traducir; el mensaje dice cómo resolverlo."""


class _Liblouis:
    """Llamadas a la DLL. No admite hilos simultáneos, así que se serializan."""

    def __init__(self, carpeta: Path) -> None:
        ruta = carpeta / "liblouis.dll"
        if not ruta.is_file():
            raise ErrorTraduccion(
                M_("Falta la biblioteca de traducción braille: {ruta}. "
                   "Vuelva a instalar ImaBraille o copie ahí la versión de liblouis para "
                   "Windows de 64 bits.", ruta=ruta)
            )
        try:
            self._dll = ctypes.WinDLL(str(ruta))
        except OSError as error:
            raise ErrorTraduccion(
                M_("Windows no puede cargar {ruta}. Compruebe que es la versión de 64 bits "
                   "de liblouis o vuelva a instalar ImaBraille.", ruta=ruta)
            ) from error
        self._tablas = carpeta / "tables"
        self._cerrojo = threading.Lock()
        self._errores: list[str] = []
        # La DLL guarda el puntero: la referencia debe vivir tanto como ella.
        self._aviso = _TIPO_AVISO(self._anotar)
        self._dll.lou_registerLogCallback(self._aviso)
        self._ancho = self._dll.lou_charSize()
        self._codificacion = "utf-16-le" if self._ancho == 2 else "utf-32-le"

    def a_braille(self, linea: str, tabla: Tabla) -> str:
        return self._llamar(self._dll.lou_translateString, linea, tabla)

    def a_texto(self, linea: str, tabla: Tabla) -> str:
        return self._llamar(self._dll.lou_backTranslateString, linea, tabla)

    def _llamar(self, funcion: Callable[..., int], linea: str, tabla: Tabla) -> str:
        archivo = self._archivo(tabla)
        ruta = str(self._tablas / archivo).encode("mbcs")
        entrada = linea.encode(self._codificacion)
        total = len(entrada) // self._ancho
        capacidad = 8 * total + 64
        with self._cerrojo:
            while True:
                leidos, escritos = ctypes.c_int(total), ctypes.c_int(capacidad)
                salida = ctypes.create_string_buffer(capacidad * self._ancho)
                self._errores.clear()
                if not funcion(ruta, entrada, ctypes.byref(leidos), salida,
                               ctypes.byref(escritos), None, None, _MODO):
                    raise ErrorTraduccion(M_(
                        "No se puede traducir con la tabla «{tabla}» ({archivo}). "
                        "Vuelva a instalar ImaBraille. {errores}", tabla=M_(tabla.nombre),
                        archivo=archivo, errores=" ".join(self._errores)))
                if leidos.value >= total:
                    return salida.raw[:escritos.value * self._ancho].decode(self._codificacion)
                capacidad *= 2

    def _archivo(self, tabla: Tabla) -> str:
        """La tabla propia del usuario si existe; si no, la de liblouis."""
        if tabla.propia and (self._tablas / tabla.propia).is_file():
            return tabla.propia
        return tabla.archivo

    def _anotar(self, nivel: int, mensaje: bytes) -> None:
        if nivel >= _NIVEL_ERROR:
            self._errores.append(mensaje.decode("mbcs", "replace"))


_cargar = cache(_Liblouis)


class Traductor:
    """Traduce textos de varias líneas. La DLL se carga una sola vez por programa."""

    def __init__(self, carpeta: Path = CARPETA) -> None:
        self._liblouis = _cargar(carpeta)

    def a_braille(self, texto: str, tabla: Tabla) -> list[int]:
        """Máscaras del texto, con `SALTO_LINEA` en cada salto de línea."""
        lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        mascaras: list[int] = []
        for numero, linea in enumerate(lineas):
            if numero:
                mascaras.append(SALTO_LINEA)
            if linea:
                # liblouis escribe los caracteres que no están en la tabla como un código
                # «\x…» cuya barra usa el punto 7: se quitan los puntos 7 y 8.
                mascaras += [ord(celda) & 63 for celda in self._liblouis.a_braille(linea, tabla)]
        return mascaras

    def a_texto(self, mascaras: Iterable[int], tabla: Tabla) -> str:
        """Texto en tinta de las máscaras, con los mismos saltos de línea."""
        return "\n".join(
            self._liblouis.a_texto(linea, tabla) if linea else ""
            for linea in a_unicode(mascaras).split("\n")
        )
