"""Cómo se describe un rótulo en la lista del panel de rótulos."""

from imabraille.i18n import _
from imabraille.nucleo.rotulos.modelo import Origen, Rectangulo, Rotulo

_LUGARES = (
    (_("arriba a la izquierda"), _("arriba en el centro"), _("arriba a la derecha")),
    (_("a la izquierda"), _("en el centro"), _("a la derecha")),
    (_("abajo a la izquierda"), _("abajo en el centro"), _("abajo a la derecha")),
)


def lugar(zona: Rectangulo, ancho: int, alto: int) -> str:
    """Dónde está el centro de la zona al dividir la imagen en tres por tres."""
    x, y = zona.centro
    fila, columna = (min(2, max(0, int(3 * v / t))) for v, t in ((y, alto), (x, ancho)))
    return _LUGARES[fila][columna]


def texto_rotulo(rotulo: Rotulo, ancho: int, alto: int) -> str:
    """«Rótulo b: Río Ebro, arriba a la derecha, confianza alta, se omite del dibujo»."""
    nombre = _("Rótulo {clave}").format(clave=rotulo.clave) if rotulo.clave else _("Rótulo sin clave")
    fiable = (
        _("escrito a mano") if rotulo.origen is Origen.MANUAL
        else _("confianza {grado}").format(grado=_(rotulo.confianza.value)))
    destino = _("se dibuja como líneas") if rotulo.como_lineas else _("se omite del dibujo")
    sitio = lugar(rotulo.rectangulo, ancho, alto)
    return f"{nombre}: {rotulo.texto}, {sitio}, {fiable}, {destino}"
