"""Vista previa: imagen original con los puntos encima, zoom y capas."""

from collections.abc import Callable

import numpy as np
import wx

from imabraille.gui.apariencia import contraste_alto, paleta_sistema
from imabraille.i18n import _
from imabraille.nucleo.apariencia import Apariencia, Paleta, imagen_de_fondo
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.linea import Linea
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.regiones.modelo import Region
from imabraille.nucleo.rotulos.modelo import Rectangulo

ZOOM_MIN, ZOOM_MAX, PASO_ZOOM = 0.1, 8.0, 1.25
# Margen alrededor del cursor al desplazar la vista para mostrarlo, en píxeles.
MARGEN_CURSOR = 40


class Vista(wx.ScrolledWindow):
    """Dibuja la imagen y los puntos. La línea elegida se marca con trazo grueso
    discontinuo y sus puntos con cuadrados grandes, no solo con color."""

    def __init__(self, padre: wx.Window) -> None:
        super().__init__(padre, style=wx.WANTS_CHARS | wx.BORDER_SIMPLE, name=_("Vista previa"))
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.ver_imagen = not contraste_alto()
        self.ver_puntos = True
        self.zoom = 1.0
        self._apariencia = Apariencia()
        self._paleta = paleta_sistema()
        self._original: np.ndarray | None = None
        self._imagen: wx.Image | None = None
        self._mapa: wx.Bitmap | None = None
        self._encaje: Encaje | None = None
        self._malla: MallaPuntos | None = None
        self._conversion: Conversion | None = None
        self._resaltada: Linea | None = None
        self._zona: Rectangulo | None = None  # rótulo resaltado
        self._region: Region | None = None  # región resaltada
        # Cursor y selección del editor (fila, columna); los fija gui.editor.
        self._cursor: tuple[int, int] | None = None
        self.seleccion: tuple[tuple[int, int], tuple[int, int]] | None = None
        # Aviso de que han cambiado el cursor o los puntos, para la ventana de línea braille.
        self.al_cambiar: Callable[[], None] = lambda: None
        self.Bind(wx.EVT_PAINT, self._pintar)

    @property
    def cursor(self) -> tuple[int, int] | None:
        return self._cursor

    @cursor.setter
    def cursor(self, punto: tuple[int, int] | None) -> None:
        self._cursor = punto
        self.al_cambiar()

    def poner_apariencia(self, apariencia: Apariencia, paleta: Paleta) -> None:
        """Colores, tamaño de los puntos y opacidad de la imagen."""
        self._apariencia, self._paleta = apariencia, paleta
        self._preparar_imagen()
        self.Refresh()

    def poner_imagen(self, imagen: np.ndarray, encaje: Encaje) -> None:
        """Imagen BGR nueva; se ajusta al tamaño de la vista."""
        self._original = imagen
        self._preparar_imagen()
        self._quitar_puntos()
        self._encaje = encaje
        self.ajustar()

    def vaciar(self) -> None:
        """Deja la vista sin imagen ni puntos."""
        self._original = self._imagen = self._mapa = self._encaje = None
        self._quitar_puntos()
        self.Refresh()

    def _quitar_puntos(self) -> None:
        self._malla = self._conversion = self._resaltada = self._zona = self._region = None
        self.al_cambiar()

    def _preparar_imagen(self) -> None:
        """Imagen con el color y la opacidad elegidos. Con contraste alto no se cambia el color."""
        if self._original is None:
            return
        color = None if contraste_alto() else self._apariencia.imagen_color
        rgb = imagen_de_fondo(
            self._original, color, self._paleta.fondo, self._apariencia.imagen_opacidad)
        alto, ancho = rgb.shape[:2]
        self._imagen, self._mapa = wx.Image(ancho, alto, rgb.tobytes()), None

    def poner_resultado(self, malla: MallaPuntos, conversion: Conversion, encaje: Encaje) -> None:
        self._malla, self._conversion, self._encaje = malla, conversion, encaje
        self.al_cambiar()
        self.Refresh()

    def resaltar(self, linea: Linea | None) -> None:
        self._resaltada = linea
        self.Refresh()

    def resaltar_zona(self, zona: Rectangulo | None, desplazar: bool) -> None:
        """Rodea una zona de la imagen y, si se pide, desplaza la vista hasta ella."""
        self._zona = zona
        if desplazar and zona is not None and self._malla is not None:
            punto = self._malla.mm_a_punto(*self._encaje.a_mm(*zona.centro))
            if punto is not None:
                self.mostrar_punto(*punto)
        self.Refresh()

    def resaltar_region(self, region: Region | None, desplazar: bool) -> None:
        """Marca el contorno de una región y, si se pide, desplaza la vista hasta ella."""
        self._region = region
        if desplazar and region is not None and self._malla is not None:
            punto = self._malla.mm_a_punto(*region.centro)
            if punto is not None:
                self.mostrar_punto(*punto)
        self.Refresh()

    def zona_marcada(self) -> Rectangulo | None:
        """Zona de la imagen que cubre la selección o el cursor; None si queda fuera."""
        if self._malla is None or self.cursor is None:
            return None
        (f0, c0), (f1, c1) = self.seleccion or (self.cursor, self.cursor)
        medio = self._malla.pagina.distancia_mm / 2
        x0, y0 = self._malla.punto_a_mm(min(f0, f1), min(c0, c1))
        x1, y1 = self._malla.punto_a_mm(max(f0, f1), max(c0, c1))
        izquierda, arriba = (round(v / self.zoom) for v in self._a_pantalla(x0 - medio, y0 - medio))
        derecha, abajo = (round(v / self.zoom) for v in self._a_pantalla(x1 + medio, y1 + medio))
        izquierda, arriba = max(0, izquierda), max(0, arriba)
        derecha, abajo = min(self._imagen.Width, derecha), min(self._imagen.Height, abajo)
        if izquierda >= derecha or arriba >= abajo:
            return None
        return Rectangulo(izquierda, arriba, derecha - izquierda, abajo - arriba)

    def ajustar(self) -> None:
        """Zoom que hace caber la imagen entera."""
        if self._imagen is None:
            return
        ancho, alto = self.GetClientSize()
        self._poner_zoom(min(ancho / self._imagen.Width, alto / self._imagen.Height))

    def acercar(self) -> None:
        self._poner_zoom(self.zoom * PASO_ZOOM)

    def alejar(self) -> None:
        self._poner_zoom(self.zoom / PASO_ZOOM)

    def _poner_zoom(self, zoom: float) -> None:
        self.zoom = min(ZOOM_MAX, max(ZOOM_MIN, zoom))
        self._mapa = None
        if self._imagen is not None:
            self.SetVirtualSize(
                round(self._imagen.Width * self.zoom), round(self._imagen.Height * self.zoom))
            self.SetScrollRate(10, 10)
        self.Refresh()

    @property
    def malla(self) -> MallaPuntos | None:
        return self._malla

    def punto_en(self, x: int, y: int) -> tuple[int, int] | None:
        """Fila y columna del punto de la malla más cercano a la posición del ratón."""
        if self._malla is None or self._encaje is None:
            return None
        logica = self.CalcUnscrolledPosition(wx.Point(x, y))
        encaje = self._encaje
        x_mm = logica.x / self.zoom * encaje.mm_por_px + encaje.desplazamiento_x_mm
        y_mm = logica.y / self.zoom * encaje.mm_por_px + encaje.desplazamiento_y_mm
        return self._malla.mm_a_punto(x_mm, y_mm)

    def mostrar_punto(self, fila: int, columna: int) -> None:
        """Desplaza la vista lo justo para que se vea el punto."""
        if self._malla is None or self._encaje is None:
            return
        x, y = self._a_pantalla(*self._malla.punto_a_mm(fila, columna))
        inicio_x, inicio_y = self.CalcUnscrolledPosition(wx.Point(0, 0))
        ancho, alto = self.GetClientSize()
        nuevo_x, nuevo_y = inicio_x, inicio_y
        if not inicio_x + MARGEN_CURSOR <= x <= inicio_x + ancho - MARGEN_CURSOR:
            nuevo_x = round(x - ancho / 2)
        if not inicio_y + MARGEN_CURSOR <= y <= inicio_y + alto - MARGEN_CURSOR:
            nuevo_y = round(y - alto / 2)
        unidad_x, unidad_y = self.GetScrollPixelsPerUnit()
        if (nuevo_x, nuevo_y) != (inicio_x, inicio_y):
            self.Scroll(max(0, nuevo_x) // max(unidad_x, 1), max(0, nuevo_y) // max(unidad_y, 1))
        self.Refresh()

    def _a_pantalla(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        encaje, escala = self._encaje, self.zoom / self._encaje.mm_por_px
        return ((x_mm - encaje.desplazamiento_x_mm) * escala,
                (y_mm - encaje.desplazamiento_y_mm) * escala)

    def _pintar(self, _evento: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        self.DoPrepareDC(dc)
        fondo = wx.Colour(self._paleta.fondo)
        dc.SetBackground(wx.Brush(fondo))
        dc.Clear()
        if self._imagen is None or self._encaje is None:
            return
        if self.ver_imagen:
            if self._mapa is None:
                escalada = self._imagen.Scale(
                    max(1, round(self._imagen.Width * self.zoom)),
                    max(1, round(self._imagen.Height * self.zoom)),
                    wx.IMAGE_QUALITY_HIGH,
                )
                self._mapa = wx.Bitmap(escalada)
            dc.DrawBitmap(self._mapa, 0, 0)
        if self.ver_puntos and self._malla is not None:
            self._pintar_puntos(dc, wx.Colour(self._paleta.puntos), fondo)
        if self._resaltada is not None:
            self._pintar_resaltada(dc, fondo)
        if self._zona is not None:
            self._pintar_zona(dc, fondo)
        if self._region is not None:
            self._pintar_region(dc, fondo)
        if self._malla is not None:
            self._pintar_cursor(dc, fondo)

    def _radio(self) -> float:
        paso = self._malla.pagina.distancia_mm / self._encaje.mm_por_px * self.zoom
        return max(1.5, paso * 0.3 * self._apariencia.punto_pct / 100)

    def _pintar_puntos(self, dc: wx.DC, color: wx.Colour, fondo: wx.Colour) -> None:
        radio, lado = self._radio(), 2 * self._radio()
        filas, columnas = np.nonzero(self._malla.matriz)
        circulos = []
        for fila, columna in zip(filas.tolist(), columnas.tolist()):
            x, y = self._a_pantalla(*self._malla.punto_a_mm(fila, columna))
            circulos.append((round(x - radio), round(y - radio), round(lado), round(lado)))
        # Borde del color de fondo para que el punto se distinga sobre la imagen.
        dc.DrawEllipseList(circulos, wx.Pen(fondo, 1), wx.Brush(color))

    def _pintar_resaltada(self, dc: wx.DC, fondo: wx.Colour) -> None:
        color = wx.Colour(self._paleta.resaltado)
        linea = self._resaltada
        trazo = [wx.Point(round(x * self.zoom), round(y * self.zoom)) for x, y in linea.puntos]
        if len(trazo) > 1:
            # Reborde del color de fondo para que se distinga sobre cualquier imagen.
            for lapiz in (wx.Pen(fondo, 6), wx.Pen(color, 4, wx.PENSTYLE_SHORT_DASH)):
                dc.SetPen(lapiz)
                dc.DrawLines(trazo)
        if self._conversion is None or self._malla is None:
            return
        radio = self._radio() * 1.8
        dc.SetPen(wx.Pen(color, 3))
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        for (fila, columna), lineas in self._conversion.origen.items():
            if linea.identificador in lineas and self._malla.tiene(fila, columna):
                x, y = self._a_pantalla(*self._malla.punto_a_mm(fila, columna))
                dc.DrawRectangle(round(x - radio), round(y - radio), round(2 * radio), round(2 * radio))

    def _pintar_zona(self, dc: wx.DC, fondo: wx.Colour) -> None:
        zona, margen = self._zona, 4
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        for lapiz in (wx.Pen(fondo, 6), wx.Pen(wx.Colour(self._paleta.resaltado), 4, wx.PENSTYLE_SHORT_DASH)):
            dc.SetPen(lapiz)
            dc.DrawRectangle(
                round(zona.x * self.zoom) - margen, round(zona.y * self.zoom) - margen,
                round(zona.ancho * self.zoom) + 2 * margen, round(zona.alto * self.zoom) + 2 * margen)

    def _pintar_region(self, dc: wx.DC, fondo: wx.Colour) -> None:
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        for lapiz in (wx.Pen(fondo, 6), wx.Pen(wx.Colour(self._paleta.resaltado), 4, wx.PENSTYLE_SHORT_DASH)):
            dc.SetPen(lapiz)
            for poligono in (self._region.exterior, *self._region.huecos):
                vertices = [self._a_pantalla(x, y) for x, y in poligono]
                dc.DrawPolygon([wx.Point(round(x), round(y)) for x, y in vertices])

    def _pintar_cursor(self, dc: wx.DC, fondo: wx.Colour) -> None:
        """Selección con trazo discontinuo; cursor como cuadrado doble con cruz,
        de forma que se distinga sin depender del color."""
        mitad = self._radio() * 2.2
        if self.seleccion is not None:
            (f0, c0), (f1, c1) = self.seleccion
            x0, y0 = self._a_pantalla(*self._malla.punto_a_mm(min(f0, f1), min(c0, c1)))
            x1, y1 = self._a_pantalla(*self._malla.punto_a_mm(max(f0, f1), max(c0, c1)))
            dc.SetBrush(wx.TRANSPARENT_BRUSH)
            color = wx.Colour(self._paleta.seleccion)
            for lapiz in (wx.Pen(fondo, 4), wx.Pen(color, 2, wx.PENSTYLE_LONG_DASH)):
                dc.SetPen(lapiz)
                dc.DrawRectangle(
                    round(x0 - mitad), round(y0 - mitad),
                    round(x1 - x0 + 2 * mitad), round(y1 - y0 + 2 * mitad))
        if self.cursor is None:
            return
        x, y = self._a_pantalla(*self._malla.punto_a_mm(*self.cursor))
        dc.SetBrush(wx.TRANSPARENT_BRUSH)
        for color, grosor, lado in ((fondo, 5, mitad), (wx.Colour(self._paleta.cursor), 2, mitad)):
            dc.SetPen(wx.Pen(color, grosor))
            dc.DrawRectangle(round(x - lado), round(y - lado), round(2 * lado), round(2 * lado))
        largo = round(mitad * 2)
        dc.DrawLine(round(x) - largo, round(y), round(x - mitad), round(y))
        dc.DrawLine(round(x + mitad), round(y), round(x) + largo, round(y))
        dc.DrawLine(round(x), round(y) - largo, round(x), round(y - mitad))
        dc.DrawLine(round(x), round(y + mitad), round(x), round(y) + largo)
