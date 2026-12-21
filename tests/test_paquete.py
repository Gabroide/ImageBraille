"""Comprueba que el paquete se importa y que el núcleo no depende de la interfaz."""

import subprocess
import sys

import imabraille


def test_paquete_se_importa() -> None:
    assert imabraille.__version__


def test_version_por_linea_de_ordenes() -> None:
    resultado = subprocess.run(
        [sys.executable, "-m", "imabraille", "--version"],
        capture_output=True, text=True, check=True,
    )
    assert imabraille.__version__ in resultado.stdout


def test_nucleo_no_importa_wx_ni_win32print() -> None:
    codigo = (
        "import sys, pkgutil, importlib, imabraille.nucleo as n\n"
        "for m in pkgutil.walk_packages(n.__path__, 'imabraille.nucleo.'):\n"
        "    importlib.import_module(m.name)\n"
        "print(','.join(x for x in ('wx', 'win32print') if x in sys.modules))\n"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, check=True
    )
    assert resultado.stdout.strip() == ""
