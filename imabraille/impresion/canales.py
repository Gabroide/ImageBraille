"""Canales de envío de un trabajo: cola de Windows en RAW, TCP y archivo.

Todos ofrecen `enviar(datos, nombre_trabajo)` y lanzan ErrorEnvio con un
mensaje comprensible. `win32print` solo se importa al usarlo.
"""

import socket
from pathlib import Path
from typing import Protocol

from imabraille.i18n import _, traducir
from imabraille.nucleo.errores import explicar_archivo

PUERTO_PREDETERMINADO = 9100
TIEMPO_LIMITE_PREDETERMINADO = 10.0


class ErrorEnvio(Exception):
    """No se pudo entregar el trabajo; el mensaje es para el usuario."""


class Canal(Protocol):
    """Destino al que se envían los bytes de un trabajo."""

    def enviar(self, datos: bytes, nombre_trabajo: str) -> None: ...


def _win32print():
    """Importa win32print o explica que falta."""
    try:
        import win32print
    except ImportError:
        raise ErrorEnvio(
            _("No se puede usar la cola de Windows: falta el paquete pywin32. "
              "Reinstale el programa, envíe por red o guarde un archivo .prn.")
        ) from None
    return win32print


def _mensaje_windows(error: Exception) -> str:
    """Texto legible de un error de pywin32."""
    return getattr(error, "strerror", None) or str(error)


def listar_colas() -> list[str]:
    """Nombres de las colas de impresión instaladas, locales y de red."""
    win32print = _win32print()
    banderas = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    try:
        impresoras = win32print.EnumPrinters(banderas, None, 1)
    except Exception as error:
        raise ErrorEnvio(
            _("No se pudieron listar las impresoras: {error} "
              "Compruebe que el servicio Cola de impresión de Windows está iniciado.").format(
                error=_mensaje_windows(error))
        ) from error
    return sorted(impresora[2] for impresora in impresoras)


class CanalColaWindows:
    """Envía los bytes sin procesar (RAW) a una cola de impresión de Windows."""

    def __init__(self, cola: str) -> None:
        self.cola = cola

    def enviar(self, datos: bytes, nombre_trabajo: str) -> None:
        win32print = _win32print()
        try:
            manejador = win32print.OpenPrinter(self.cola)
        except Exception as error:
            raise ErrorEnvio(
                _("No se encuentra la impresora «{impresora}»: {error} "
                  "Compruebe que sigue instalada en Windows y elija otra si hace falta.").format(
                    impresora=self.cola, error=_mensaje_windows(error))
            ) from error
        try:
            win32print.StartDocPrinter(manejador, 1, (nombre_trabajo, None, "RAW"))
            try:
                win32print.StartPagePrinter(manejador)
                escritos = win32print.WritePrinter(manejador, datos)
                win32print.EndPagePrinter(manejador)
            finally:
                win32print.EndDocPrinter(manejador)
        except Exception as error:
            raise ErrorEnvio(
                _("Error al enviar a «{impresora}»: {error} "
                  "Compruebe que la impresora está encendida y conectada, y vuelva a enviar.").format(
                    impresora=self.cola, error=_mensaje_windows(error))
            ) from error
        finally:
            win32print.ClosePrinter(manejador)
        if escritos != len(datos):
            raise ErrorEnvio(
                _("La cola «{impresora}» solo aceptó {escritos} de {total} bytes. "
                  "Borre el trabajo de la cola de Windows y vuelva a enviarlo.").format(
                    impresora=self.cola, escritos=escritos, total=len(datos))
            )


class CanalTCP:
    """Envía los bytes en crudo a un equipo y puerto de la red."""

    def __init__(
        self,
        equipo: str,
        puerto: int = PUERTO_PREDETERMINADO,
        tiempo_limite: float = TIEMPO_LIMITE_PREDETERMINADO,
    ) -> None:
        self.equipo = equipo
        self.puerto = puerto
        self.tiempo_limite = tiempo_limite

    def enviar(self, datos: bytes, nombre_trabajo: str) -> None:
        destino = f"{self.equipo}:{self.puerto}"
        try:
            with socket.create_connection(
                (self.equipo, self.puerto), timeout=self.tiempo_limite
            ) as conexion:
                conexion.sendall(datos)
        except socket.timeout:
            raise ErrorEnvio(
                _("La impresora {destino} no respondió en {segundos:g} s. "
                  "Compruebe que está encendida, en la misma red y con esa dirección.").format(
                    destino=destino, segundos=self.tiempo_limite)
            ) from None
        except ConnectionRefusedError:
            raise ErrorEnvio(
                _("La impresora {destino} rechazó la conexión. Compruebe el puerto "
                  "en los ajustes de red de la impresora.").format(destino=destino)
            ) from None
        except socket.gaierror:
            raise ErrorEnvio(
                _("No se encuentra el equipo «{equipo}» en la red. "
                  "Compruebe el nombre o use la dirección IP de la impresora.").format(
                    equipo=self.equipo)
            ) from None
        except OSError as error:
            raise ErrorEnvio(
                _("Error de red al enviar a {destino}: {error} "
                  "Compruebe la conexión de este equipo y la de la impresora.").format(
                    destino=destino, error=error.strerror or error)
            ) from None


class CanalArchivo:
    """Guarda los bytes en un archivo .prn."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = Path(ruta)

    def enviar(self, datos: bytes, nombre_trabajo: str) -> None:
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            self.ruta.write_bytes(datos)
        except OSError as error:
            raise ErrorEnvio(
                _("No se pudo guardar «{archivo}». {causa}").format(
                    archivo=self.ruta, causa=traducir(explicar_archivo(error)))
            ) from None
