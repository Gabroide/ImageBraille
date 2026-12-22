"""Perfiles de lector: los umbrales de la revisión, que se cambian en `perfiles.json`."""

import json
from dataclasses import dataclass
from pathlib import Path

from imabraille.i18n import N_

_ARCHIVO = Path(__file__).with_name("perfiles.json")
# Como se muestran. Las claves son las del archivo.
NOMBRES = {
    "principiante": N_("principiante"), "intermedio": N_("intermedio"), "experto": N_("experto")}


PERFIL_PREDETERMINADO = "intermedio"


@dataclass(frozen=True)
class Perfil:
    """Lo que un lector distingue bien.

    `densidad_max` es un porcentaje, `separacion_min`, los puntos vacíos entre dos líneas y
    `angulo_min` está en grados.
    """

    densidad_max: float
    separacion_min: int
    angulo_min: float
    tamano_min_mm: float
    tramas_max: int
    claves_max: int
    elementos_max: int


def cargar_perfiles(ruta: Path = _ARCHIVO) -> dict[str, Perfil]:
    """Los perfiles del archivo, de menos a más experto."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {nombre: Perfil(**datos[nombre]) for nombre in NOMBRES}


PERFILES = cargar_perfiles()
