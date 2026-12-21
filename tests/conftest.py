"""Los tests no tocan la configuración ni el registro reales del usuario."""

from pathlib import Path

import pytest

from herramientas.traducciones import compilar


def pytest_configure() -> None:
    """Los catálogos compilados no están en el repositorio."""
    compilar()


@pytest.fixture(autouse=True)
def datos_de_usuario(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Dirige `%APPDATA%` a una carpeta temporal."""
    carpeta = tmp_path_factory.mktemp("appdata")
    monkeypatch.setenv("APPDATA", str(carpeta))
    return carpeta
