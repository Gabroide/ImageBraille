"""Canales de envío y órdenes de impresión de la CLI, sin impresora real."""

import socket
import sys
import threading
import types
from pathlib import Path

import pytest

from imabraille.__main__ import main
from imabraille.impresion.canales import (
    CanalArchivo,
    CanalColaWindows,
    CanalTCP,
    ErrorEnvio,
    listar_colas,
)
from imabraille.impresion.decodificador import decodificar


class _ErrorWin(Exception):
    def __init__(self, texto: str) -> None:
        super().__init__(texto)
        self.strerror = texto


@pytest.fixture
def win32print_falso(monkeypatch: pytest.MonkeyPatch) -> types.SimpleNamespace:
    """Módulo win32print simulado que anota las llamadas."""
    llamadas: list[tuple] = []

    def abrir(cola: str) -> str:
        if cola != "Index":
            raise _ErrorWin("El nombre de impresora no es válido.")
        return "manejador"

    falso = types.SimpleNamespace(
        llamadas=llamadas,
        PRINTER_ENUM_LOCAL=2,
        PRINTER_ENUM_CONNECTIONS=4,
        EnumPrinters=lambda banderas, nombre, nivel: [
            (0, "", "Index", ""), (0, "", "Brother", "")
        ],
        OpenPrinter=abrir,
        StartDocPrinter=lambda h, nivel, info: llamadas.append(("inicio", info)),
        StartPagePrinter=lambda h: None,
        WritePrinter=lambda h, datos: llamadas.append(("datos", datos)) or len(datos),
        EndPagePrinter=lambda h: None,
        EndDocPrinter=lambda h: llamadas.append(("fin",)),
        ClosePrinter=lambda h: llamadas.append(("cerrar",)),
    )
    monkeypatch.setitem(sys.modules, "win32print", falso)
    return falso


def test_listar_colas(win32print_falso: types.SimpleNamespace) -> None:
    assert listar_colas() == ["Brother", "Index"]


def test_cola_windows_en_raw(win32print_falso: types.SimpleNamespace) -> None:
    CanalColaWindows("Index").enviar(b"\x1bD;", "prueba")
    assert win32print_falso.llamadas == [
        ("inicio", ("prueba", None, "RAW")),
        ("datos", b"\x1bD;"),
        ("fin",),
        ("cerrar",),
    ]


def test_cola_windows_inexistente(win32print_falso: types.SimpleNamespace) -> None:
    with pytest.raises(ErrorEnvio, match="No se encuentra la impresora «Otra»"):
        CanalColaWindows("Otra").enviar(b"x", "prueba")


def test_falta_pywin32(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "win32print", None)
    with pytest.raises(ErrorEnvio, match="pywin32"):
        listar_colas()


def _servidor_local() -> tuple[socket.socket, list[bytes], threading.Thread]:
    servidor = socket.create_server(("127.0.0.1", 0))
    recibido: list[bytes] = []

    def atender() -> None:
        conexion, _ = servidor.accept()
        with conexion:
            while trozo := conexion.recv(4096):
                recibido.append(trozo)

    hilo = threading.Thread(target=atender, daemon=True)
    hilo.start()
    return servidor, recibido, hilo


def test_tcp_contra_servidor_local() -> None:
    servidor, recibido, hilo = _servidor_local()
    with servidor:
        datos = bytes(range(256)) * 100
        CanalTCP("127.0.0.1", servidor.getsockname()[1], 5.0).enviar(datos, "prueba")
        hilo.join(5)
    assert b"".join(recibido) == datos


def test_tcp_conexion_rechazada() -> None:
    with socket.create_server(("127.0.0.1", 0)) as libre:
        puerto = libre.getsockname()[1]
    with pytest.raises(ErrorEnvio, match="127.0.0.1:"):
        CanalTCP("127.0.0.1", puerto, 2.0).enviar(b"x", "prueba")


def test_archivo(tmp_path: Path) -> None:
    ruta = tmp_path / "sub" / "trabajo.prn"
    CanalArchivo(ruta).enviar(b"abc", "trabajo")
    assert ruta.read_bytes() == b"abc"


def test_cli_calibrar_e_impresoras(
    tmp_path: Path, win32print_falso: types.SimpleNamespace, capsys: pytest.CaptureFixture
) -> None:
    salida = tmp_path / "salida" / "calibracion.prn"
    assert main(["calibrar", "--papel", "A4", "--distancia", "2.0", "--salida", str(salida)]) == 0
    assert decodificar(salida.read_bytes()).distancia_mm == 2.0
    assert main(["impresoras"]) == 0
    assert "Index" in capsys.readouterr().out


def test_cli_imprimir_pide_confirmacion(
    tmp_path: Path, win32print_falso: types.SimpleNamespace
) -> None:
    prn = tmp_path / "c.prn"
    main(["calibrar", "--salida", str(prn)])
    preguntas: list[str] = []
    no = lambda texto: preguntas.append(texto) or "n"  # noqa: E731
    assert main(["imprimir", str(prn), "--cola", "Index"], no) == 1
    assert "Index" in preguntas[0] and win32print_falso.llamadas == []
    assert main(["imprimir", str(prn), "--cola", "Index"], lambda _t: "s") == 0
    assert ("datos", prn.read_bytes()) in win32print_falso.llamadas


def test_cli_imprimir_por_red(tmp_path: Path) -> None:
    prn = tmp_path / "c.prn"
    main(["calibrar", "--salida", str(prn)])
    servidor, recibido, hilo = _servidor_local()
    with servidor:
        destino = f"127.0.0.1:{servidor.getsockname()[1]}"
        assert main(["imprimir", str(prn), "--red", destino], lambda _t: "sí") == 0
        hilo.join(5)
    assert b"".join(recibido) == prn.read_bytes()


def test_cli_rechaza_archivo_no_valido(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    prn = tmp_path / "malo.prn"
    prn.write_bytes(b"no es un trabajo")
    assert main(["imprimir", str(prn), "--red", "equipo:9100"], lambda _t: "s") == 2
    assert "ESC D" in capsys.readouterr().err
