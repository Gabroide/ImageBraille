"""Tablas de traducción que se ofrecen al usuario, y el idioma de los textos que las usan."""

from enum import Enum

from imabraille.i18n import N_, Contenido, contenido


class Tabla(Enum):
    """Cada opción lleva su nombre visible, su archivo de liblouis, su idioma y, si la admite,
    la tabla propia del usuario que la sustituye cuando existe junto a las de liblouis."""

    ESPANOL = (N_("Español"), "es-g1.ctb", "es", None)
    ESPANOL_CONTRAIDO = (N_("Español contraído"), "es-g2.ctb", "es", None)
    CATALAN = (N_("Catalán"), "ca-g1.ctb", "ca", None)
    # Hoy `eu.tbl` y `gl.tbl` solo incluyen `es-g1.ctb`: equivalen a la española de grado 1.
    # Los signos propios se añaden en la tabla propia, que incluye `es-g1.ctb`.
    EUSKERA = (N_("Euskera"), "eu.tbl", "eu", "imabraille-eu.ctb")
    GALLEGO = (N_("Gallego"), "gl.tbl", "gl", "imabraille-gl.ctb")

    def __init__(self, nombre: str, archivo: str, idioma: str, propia: str | None) -> None:
        self.nombre = nombre
        self.archivo = archivo
        self.idioma = idioma
        self.propia = propia


IGUAL_QUE_TABLA = "tabla"
_idioma_elegido = IGUAL_QUE_TABLA


def elegir_contenidos(idioma: str) -> None:
    """Fija el idioma de los textos que se imprimen, o `IGUAL_QUE_TABLA`."""
    global _idioma_elegido
    _idioma_elegido = idioma


def contenido_de(tabla: Tabla) -> Contenido:
    """Traductor de los textos que se imprimen con la tabla."""
    return contenido(tabla.idioma if _idioma_elegido == IGUAL_QUE_TABLA else _idioma_elegido)


def tabla_de_idioma(idioma: str) -> Tabla:
    """Primera tabla del idioma («eu» o «eu-ES»); la española si no hay ninguna."""
    codigo = idioma.split("-")[0].lower()
    return next((tabla for tabla in Tabla if tabla.idioma == codigo), Tabla.ESPANOL)
