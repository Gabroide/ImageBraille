"""Indicador de foco: un rectángulo alrededor del control con el foco."""

import wx


class Tira(wx.Window):
    """Un lado del rectángulo. No recibe el foco."""

    def __init__(self, padre: wx.Window) -> None:
        super().__init__(padre, size=(0, 0))
        self.color, self.fondo = wx.BLACK, wx.WHITE
        self.discontinua = False
        self.DisableFocusFromKeyboard()
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._pintar)
        self.Hide()

    def _pintar(self, _evento: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.fondo if self.discontinua else self.color))
        dc.Clear()
        if not self.discontinua:
            return
        ancho, alto = self.GetClientSize()
        grosor = min(ancho, alto)
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(self.color))
        for inicio in range(0, max(ancho, alto), max(1, 5 * grosor)):
            if ancho > alto:
                dc.DrawRectangle(inicio, 0, 3 * grosor, alto)
            else:
                dc.DrawRectangle(0, inicio, ancho, 3 * grosor)


class Anillo:
    """Rodea un control con cuatro ventanas finas, hermanas suyas.

    Así no depende de que Windows repinte el padre y no queda nada dibujado al
    cambiar de control.
    """

    def __init__(self, raiz: wx.Window) -> None:
        self._tiras = [Tira(raiz) for _ in range(4)]
        self._control: wx.Window | None = None
        self._grosor = 2

    def configurar(self, grosor: int, color: wx.Colour, fondo: wx.Colour, discontinua: bool) -> None:
        self._grosor = grosor
        for tira in self._tiras:
            tira.color, tira.fondo, tira.discontinua = color, fondo, discontinua
            tira.Refresh()
        self._colocar()

    def rodear(self, control: wx.Window) -> None:
        """Pasa el rectángulo al control dado."""
        if control is self._control:
            return
        if self._control:
            self._control.Unbind(wx.EVT_SIZE, handler=self._al_mover)
            self._control.Unbind(wx.EVT_MOVE, handler=self._al_mover)
        self._control = control
        control.Bind(wx.EVT_SIZE, self._al_mover)
        control.Bind(wx.EVT_MOVE, self._al_mover)
        for tira in self._tiras:
            tira.Hide()
            if tira.GetParent() is not control.GetParent():
                tira.Reparent(control.GetParent())
        self._colocar()

    def _al_mover(self, evento: wx.Event) -> None:
        evento.Skip()
        self._colocar()

    def _colocar(self) -> None:
        if not self._control:
            return
        x, y, ancho, alto = self._control.GetRect()
        g = self._grosor
        lados = (
            (x - g, y - g, ancho + 2 * g, g), (x - g, y + alto, ancho + 2 * g, g),
            (x - g, y, g, alto), (x + ancho, y, g, alto),
        )
        for tira, lado in zip(self._tiras, lados):
            tira.SetSize(*lado)
            tira.Show()
