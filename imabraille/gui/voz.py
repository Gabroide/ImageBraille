"""Anuncios para el lector de pantalla con wx.Accessible, la barra de estado y avisos."""

from collections.abc import Callable

import wx

from imabraille.i18n import traducir


class _Accesible(wx.Accessible):
    """Da como nombre del control el último anuncio."""

    def __init__(self, ventana: wx.Window, texto: str) -> None:
        super().__init__(ventana)
        self.texto = texto

    def GetName(self, hijo: int) -> tuple[int, str]:  # noqa: N802 (nombre de wx)
        return wx.ACC_OK, self.texto


class _AccesibleAviso(_Accesible):
    """Papel de alerta: NVDA lee las alertas sin mover el foco."""

    def GetRole(self, hijo: int) -> tuple[int, int]:  # noqa: N802 (nombre de wx)
        return wx.ACC_OK, wx.ROLE_SYSTEM_ALERT


class Aviso(wx.StaticText):
    """Texto visible que el lector de pantalla lee cuando cambia, esté donde esté el foco."""

    def __init__(self, padre: wx.Window) -> None:
        super().__init__(padre)
        self._accesible = _AccesibleAviso(self, "")
        self.SetAccessible(self._accesible)

    def avisar(self, texto: str) -> None:
        """Muestra el texto y, si es nuevo, lo anuncia. Los del núcleo se traducen aquí."""
        texto = traducir(texto)
        if texto == self._accesible.texto:
            return
        self._accesible.texto = texto
        self.SetLabelText(texto)
        if texto:
            wx.Accessible.NotifyEvent(wx.ACC_EVENT_SYSTEM_ALERT, self, wx.OBJID_CLIENT, wx.ACC_SELF)


class Voz:
    """Cambia el nombre accesible del control y avisa con NotifyEvent; el lector
    de pantalla lee el nombre nuevo del control con el foco. La barra de estado
    muestra siempre el mismo texto."""

    def __init__(self, ventana: wx.Window, estado: Callable[[str], None]) -> None:
        self._ventana = ventana
        self._estado = estado
        self._accesible = _Accesible(ventana, ventana.GetName())
        ventana.SetAccessible(self._accesible)

    def anunciar(self, texto: str) -> None:
        texto = traducir(texto)
        self._estado(texto)
        # Un nombre igual al anterior no se vuelve a leer: se distingue con un espacio.
        if texto == self._accesible.texto:
            texto += " "
        self._accesible.texto = texto
        wx.Accessible.NotifyEvent(
            wx.ACC_EVENT_OBJECT_NAMECHANGE, self._ventana, wx.OBJID_CLIENT, wx.ACC_SELF
        )
