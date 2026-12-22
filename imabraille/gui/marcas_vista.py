"""Marcas de la vista que rodean una zona; cada clase tiene su forma, no solo su color."""

from collections.abc import Callable, Iterable, Sequence

import wx

from imabraille.nucleo.hojas.division import Division

# Largo máximo de cada lado de las esquinas de un hallazgo, en píxeles.
ESQUINA = 18


def mapa_escalado(imagen: wx.Image, zoom: float) -> wx.Bitmap:
    """La imagen al tamaño que tiene en pantalla."""
    ancho, alto = (max(1, round(largo * zoom)) for largo in (imagen.Width, imagen.Height))
    return wx.Bitmap(imagen.Scale(ancho, alto, wx.IMAGE_QUALITY_HIGH))


def marcar_rectangulo(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, x: float, y: float, ancho: float, alto: float
) -> None:
    """Rectángulo discontinuo, con reborde del color de fondo para que se vea en cualquier imagen."""
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    for lapiz in _lapices(fondo, color):
        dc.SetPen(lapiz)
        dc.DrawRectangle(round(x), round(y), round(ancho), round(alto))


def marcar_linea(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, trazo: Sequence[tuple[float, float]]
) -> None:
    """Línea discontinua, con reborde del color de fondo."""
    if len(trazo) > 1:
        for lapiz in _lapices(fondo, color):
            dc.SetPen(lapiz)
            dc.DrawLines([wx.Point(round(x), round(y)) for x, y in trazo])


def marcar_puntos(
    dc: wx.DC, color: wx.Colour, mitad: float, centros: Iterable[tuple[float, float]]
) -> None:
    """Un cuadrado alrededor de cada punto."""
    dc.SetPen(wx.Pen(color, 3))
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    for x, y in centros:
        dc.DrawRectangle(round(x - mitad), round(y - mitad), round(2 * mitad), round(2 * mitad))


def marcar_poligonos(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, poligonos: Sequence[Sequence[tuple[float, float]]]
) -> None:
    """Contornos discontinuos."""
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    for lapiz in _lapices(fondo, color):
        dc.SetPen(lapiz)
        for poligono in poligonos:
            dc.DrawPolygon([wx.Point(round(x), round(y)) for x, y in poligono])


def marcar_hallazgo(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, x0: float, y0: float, x1: float, y1: float
) -> None:
    """Cuatro esquinas gruesas de trazo continuo, unidas por un rectángulo de puntos."""
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    dc.SetPen(wx.Pen(color, 2, wx.PENSTYLE_DOT))
    dc.DrawRectangle(round(x0), round(y0), round(x1 - x0), round(y1 - y0))
    largo_x, largo_y = min(ESQUINA, (x1 - x0) / 3), min(ESQUINA, (y1 - y0) / 3)
    for lapiz in (wx.Pen(fondo, 9), wx.Pen(color, 5)):
        dc.SetPen(lapiz)
        for x, dx in ((x0, largo_x), (x1, -largo_x)):
            for y, dy in ((y0, largo_y), (y1, -largo_y)):
                dc.DrawLines([
                    wx.Point(round(a), round(b)) for a, b in ((x + dx, y), (x, y), (x, y + dy))])


def marcar_seleccion(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, x: float, y: float, ancho: float, alto: float
) -> None:
    """Rectángulo fino de trazos largos."""
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    for lapiz in (wx.Pen(fondo, 4), wx.Pen(color, 2, wx.PENSTYLE_LONG_DASH)):
        dc.SetPen(lapiz)
        dc.DrawRectangle(round(x), round(y), round(ancho), round(alto))


def marcar_cursor(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, x: float, y: float, mitad: float
) -> None:
    """Cuadrado doble con cruz alrededor de un punto."""
    dc.SetBrush(wx.TRANSPARENT_BRUSH)
    for lapiz in (wx.Pen(fondo, 5), wx.Pen(color, 2)):
        dc.SetPen(lapiz)
        dc.DrawRectangle(round(x - mitad), round(y - mitad), round(2 * mitad), round(2 * mitad))
    largo = round(mitad * 2)
    dc.DrawLine(round(x) - largo, round(y), round(x - mitad), round(y))
    dc.DrawLine(round(x + mitad), round(y), round(x) + largo, round(y))
    dc.DrawLine(round(x), round(y) - largo, round(x), round(y - mitad))
    dc.DrawLine(round(x), round(y + mitad), round(x), round(y) + largo)


def marcar_cortes(
    dc: wx.DC, fondo: wx.Colour, color: wx.Colour, division: Division,
    esquina: Callable[[int, int], tuple[float, float]],
) -> None:
    """Cortes entre hojas y número de cada una. `esquina` sitúa la de un punto de la malla.

    Donde empieza una hoja, trazo y punto; donde acaba la anterior, puntos.
    """
    filas, columnas = division.hojas[-1].zona.fila1 + 1, division.hojas[-1].zona.columna1 + 1
    for franja, estilo in ((division.solape, wx.PENSTYLE_DOT), (0, wx.PENSTYLE_DOT_DASH)):
        extremos = [((0, c + franja), (filas, c + franja)) for c in division.cortes_columnas]
        extremos += [((f + franja, 0), (f + franja, columnas)) for f in division.cortes_filas]
        for lapiz in (wx.Pen(fondo, 4), wx.Pen(color, 2, estilo)):
            dc.SetPen(lapiz)
            for inicio, fin in extremos:
                dc.DrawLine(*map(round, (*esquina(*inicio), *esquina(*fin))))
    dc.SetTextForeground(color)
    dc.SetTextBackground(fondo)
    dc.SetBackgroundMode(wx.BRUSHSTYLE_SOLID)
    for hoja in division.hojas:
        x, y = esquina(hoja.zona.fila0, hoja.zona.columna0)
        dc.DrawText(f" {hoja.numero} ", round(x) + 4, round(y) + 4)


def _lapices(fondo: wx.Colour, color: wx.Colour) -> tuple[wx.Pen, wx.Pen]:
    return wx.Pen(fondo, 6), wx.Pen(color, 4, wx.PENSTYLE_SHORT_DASH)
