"""Fichas de trabajo en PDF: copia en tinta y papel microcapsulado."""

from pathlib import Path

from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado
from imabraille.nucleo.ajustes_tinta import AjustesTinta
from imabraille.nucleo.aula.alumnado import Alumno
from imabraille.nucleo.fichas.composicion import componer, componer_microcapsulado, tabla_de
from imabraille.nucleo.fichas.modelo import Ficha, Version

from .microcapsulado import OpcionesMicrocapsulado, exportar_microcapsulado
from .tinta_pdf import OpcionesTinta, exportar_tinta


def exportar_ficha_tinta(
    ficha: Ficha, ruta: Path, version: Version = Version.ALUMNO, alumno: Alumno | None = None,
    ajustes: AjustesTinta = AjustesTinta(),
) -> tuple[str, ...]:
    """Guarda la copia en tinta y devuelve los avisos. Lanza como `componer` y `exportar_tinta`."""
    return exportar_tinta(
        componer(ficha, version, alumno), OpcionesTinta(ficha.pagina, ajustes), ruta)


def exportar_ficha_microcapsulado(
    ficha: Ficha, ruta: Path, version: Version = Version.ALUMNO, alumno: Alumno | None = None,
    ajustes: AjustesMicrocapsulado = AjustesMicrocapsulado(), papel: str | None = None,
) -> tuple[str, ...]:
    """Guarda el PDF y devuelve los avisos. Lanza como `componer` y `exportar_microcapsulado`."""
    opciones = OpcionesMicrocapsulado(ficha.pagina, papel, tabla_de(ficha, alumno), ajustes)
    return exportar_microcapsulado(
        componer_microcapsulado(ficha, version, alumno), opciones, ruta)
