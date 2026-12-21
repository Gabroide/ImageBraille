"""Mensajes de error comprensibles y registro con la traza."""

import errno
from pathlib import Path

import pytest

from imabraille import __main__ as cli
from imabraille.impresion.canales import CanalArchivo, ErrorEnvio
from imabraille.nucleo.configuracion import ruta_registro
from imabraille.nucleo.errores import anotar, explicar_archivo, iniciar_registro
from imabraille.nucleo.imagen import ImagenNoValida, cargar


@pytest.mark.parametrize(
    ("error", "texto"),
    [
        (FileNotFoundError(errno.ENOENT, "No such file"), "no existe"),
        (PermissionError(errno.EACCES, "Permission denied"), "otro programa"),
        (OSError(errno.ENOSPC, "No space left"), "lleno"),
        (OSError(errno.EIO, "Fallo raro"), "Fallo raro"),
    ],
)
def test_causa_del_error_de_archivo(error: OSError, texto: str) -> None:
    mensaje = explicar_archivo(error)
    assert texto in mensaje
    assert "Errno" not in mensaje


def test_imagen_que_falta_dice_que_hacer(tmp_path: Path) -> None:
    with pytest.raises(ImagenNoValida, match="Compruebe la ruta"):
        cargar(tmp_path / "falta.png")


def test_archivo_que_no_se_puede_escribir(tmp_path: Path) -> None:
    with pytest.raises(ErrorEnvio, match="elija otra carpeta"):
        CanalArchivo(tmp_path).enviar(b"x", "prueba")


def test_registro_en_la_carpeta_del_usuario(datos_de_usuario: Path) -> None:
    assert ruta_registro() == datos_de_usuario / "ImaBraille" / "registro.txt"
    iniciar_registro(ruta_registro())
    try:
        raise RuntimeError("avería")
    except RuntimeError as error:
        anotar("Al probar", error)
    texto = ruta_registro().read_text(encoding="utf-8")
    assert "Al probar" in texto
    assert "Traceback" in texto and "avería" in texto


def test_sin_permiso_se_sigue_sin_registro(tmp_path: Path) -> None:
    estorbo = tmp_path / "archivo"
    estorbo.write_bytes(b"")
    iniciar_registro(estorbo / "registro.txt")
    anotar("No debe fallar", RuntimeError("x"))


def test_error_no_previsto_en_la_cli(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fallar(*_args: object) -> int:
        raise RuntimeError("detalle interno")

    monkeypatch.setitem(cli._ORDENES, "impresoras", fallar)
    assert cli.main(["impresoras"]) == 3
    salida = capsys.readouterr().err
    assert "registro.txt" in salida and "detalle interno" not in salida
    assert "detalle interno" in ruta_registro().read_text(encoding="utf-8")
