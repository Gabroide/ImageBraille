"""Dot Pad, con el SDK oficial de Windows (`vendor/dotpad`).

Funciones, avisos y teclas: `DotSDKAPI.h` y el LEEME de la versión 3.0.3. Orden de los pines:
figuras `graphic-mode.png` y `dotpad-info2.png` de la documentación del fabricante.
"""

import ctypes
from ctypes import wintypes
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from imabraille.i18n import M_
from imabraille.nucleo.malla import MallaPuntos

from .modelo import Aparato, Avisar, Boton, Conexion, ErrorPantalla, Suceso

RUTA = Path(__file__).resolve().parents[4] / "vendor" / "dotpad" / "DotPadSDK-3.0.3.dll"
_COLUMNAS, _FILAS = 60, 40
# Valor de cada pin de una celda: los bits 0 a 3 bajan por la izquierda y los 4 a 7, por la derecha.
_PESOS = np.array([[1, 16], [2, 32], [4, 64], [8, 128]])
_CONECTADO, _DESCONECTADO = 0, 1  # DOT_DATA_CODE
# DOT_KEY_CODE. Las combinaciones de teclas no se usan.
_TECLAS = {
    0: Boton.ARRIBA, 1: Boton.ABAJO, 2: Boton.ALEJAR, 3: Boton.ACERCAR,
    12: Boton.IZQUIERDA, 13: Boton.DERECHA}
_AL_ENCONTRAR = ctypes.WINFUNCTYPE(None, wintypes.LPCWSTR)
_AL_AVISAR = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p)
# El SDK las puede llamar en cualquier momento, también después de desconectar: no se liberan.
_CONSERVADAS: list[tuple[Any, ...]] = []
_FUNCIONES: dict[str, tuple[type | None, list[type]]] = {
    "DOT_PAD_REGISTER_MESSAGE_CALLBACK": (None, [_AL_AVISAR]),
    "DOT_PAD_REGISTER_KEY_CALLBACK": (None, [_AL_AVISAR]),
    "DOT_PAD_USB_SCAN": (None, [_AL_ENCONTRAR]),
    "DOT_PAD_USB_SCAN_STOP": (None, []),
    "DOT_PAD_BLE_SCAN": (None, [_AL_ENCONTRAR]),
    "DOT_PAD_BLE_SCAN_STOP": (None, []),
    "DOT_PAD_CONNECT_SERIAL": (None, [wintypes.LPCWSTR]),
    "DOT_PAD_CONNECT_BLE": (None, [wintypes.LPCWSTR]),
    "DOT_PAD_DISCONNECT": (ctypes.c_bool, [ctypes.c_void_p]),
    "DOT_PAD_DISPLAY_DATA": (ctypes.c_bool, [ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]),
}


def a_celdas(malla: MallaPuntos) -> bytes:
    """Un byte por celda de 2 × 4 pines, de izquierda a derecha y de arriba abajo."""
    celdas = malla.matriz.reshape(_FILAS // 4, 4, _COLUMNAS // 2, 2).astype(int)
    return np.einsum("aibj,ij->ab", celdas, _PESOS).astype(np.uint8).tobytes()


@cache
def cargar_sdk(ruta: Path = RUTA) -> ctypes.WinDLL:
    """El SDK, con los tipos de sus funciones. Lanza `ErrorPantalla`."""
    try:
        sdk = ctypes.WinDLL(str(ruta))
        for nombre, (resultado, argumentos) in _FUNCIONES.items():
            funcion = getattr(sdk, nombre)
            funcion.restype, funcion.argtypes = resultado, argumentos
    except (OSError, AttributeError) as error:
        raise ErrorPantalla(M_(
            "No se puede usar la biblioteca del Dot Pad ({ruta}). Vuelva a instalar el programa.",
            ruta=ruta)) from error
    return sdk


class DotPad:
    """Solo puede haber uno a la vez, porque el SDK avisa al último que se lo pide."""

    def __init__(self, avisar: Avisar, sdk: Any = None) -> None:
        self._sdk, self._avisar = sdk or cargar_sdk(), avisar
        self._aparato: int | None = None  # el identificador que le da el SDK
        self._respuestas = (
            _AL_AVISAR(self._al_avisar), _AL_AVISAR(self._al_pulsar),
            _AL_ENCONTRAR(lambda nombre: avisar(Aparato(nombre, Conexion.USB))),
            _AL_ENCONTRAR(lambda nombre: avisar(Aparato(nombre, Conexion.BLUETOOTH))))
        _CONSERVADAS.append(self._respuestas)
        self._sdk.DOT_PAD_REGISTER_MESSAGE_CALLBACK(self._respuestas[0])
        self._sdk.DOT_PAD_REGISTER_KEY_CALLBACK(self._respuestas[1])

    @property
    def conectado(self) -> bool:
        return self._aparato is not None

    def buscar(self) -> None:
        self._sdk.DOT_PAD_USB_SCAN(self._respuestas[2])
        self._sdk.DOT_PAD_BLE_SCAN(self._respuestas[3])

    def parar_busqueda(self) -> None:
        self._sdk.DOT_PAD_USB_SCAN_STOP()
        self._sdk.DOT_PAD_BLE_SCAN_STOP()

    def conectar(self, aparato: Aparato) -> None:
        self.parar_busqueda()
        if aparato.conexion is Conexion.USB:
            self._sdk.DOT_PAD_CONNECT_SERIAL(aparato.nombre)
        else:
            self._sdk.DOT_PAD_CONNECT_BLE(aparato.nombre)

    def desconectar(self) -> None:
        self.parar_busqueda()
        self._aparato = None
        self._sdk.DOT_PAD_DISCONNECT(None)

    def enviar(self, malla: MallaPuntos) -> None:
        celdas = a_celdas(malla)
        if self._aparato is None or not self._sdk.DOT_PAD_DISPLAY_DATA(
            celdas, len(celdas), self._aparato
        ):
            raise ErrorPantalla(M_(
                "El Dot Pad no ha recibido el dibujo. Compruebe que está encendido y vuelva a "
                "conectarlo."))

    def _al_avisar(self, aparato: int | None, codigo: int, _mensaje: bytes | None) -> None:
        if codigo == _CONECTADO:
            self._aparato = aparato
            self._avisar(Suceso.CONECTADO)
        elif codigo == _DESCONECTADO:
            self._aparato = None
            self._avisar(Suceso.DESCONECTADO)

    def _al_pulsar(self, _aparato: int | None, tecla: int, _mensaje: bytes | None) -> None:
        if tecla in _TECLAS:
            self._avisar(_TECLAS[tecla])
