"""Aplica la apariencia elegida a las ventanas: letra, colores y foco."""

import ctypes
import sys
from collections.abc import Callable, Iterator
from dataclasses import replace

import wx

from imabraille.gui.anillo import Anillo, Tira
from imabraille.i18n import _
from imabraille.nucleo.apariencia import LETRA_MIN, Apariencia, EstiloFoco, Paleta, Tema

_TEMAS_OSCUROS = (Tema.OSCURO, Tema.AMARILLO_NEGRO, Tema.BLANCO_NEGRO)
_OSCURO_AUTOMATICO, _OSCURO_SIEMPRE = 0, 1  # valores de wx.App.DarkMode_*


def contraste_alto() -> bool:
    """True si Windows tiene activado el contraste alto."""
    if sys.platform != "win32":
        return False

    class _ContrasteAlto(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwFlags", ctypes.c_uint), ("tema", ctypes.c_wchar_p)]

    datos = _ContrasteAlto(ctypes.sizeof(_ContrasteAlto), 0, None)
    ctypes.windll.user32.SystemParametersInfoW(0x42, ctypes.sizeof(datos), ctypes.byref(datos), 0)
    return bool(datos.dwFlags & 1)


def paleta_sistema() -> Paleta:
    """Colores actuales de Windows."""
    def color(indice: int) -> str:
        return wx.SystemSettings.GetColour(indice).GetAsString(wx.C2S_HTML_SYNTAX).upper()

    texto = color(wx.SYS_COLOUR_WINDOWTEXT)
    return Paleta(
        color(wx.SYS_COLOUR_WINDOW), texto, texto, texto, texto, texto, color(wx.SYS_COLOUR_HIGHLIGHT))


def control_visible(control: wx.Window) -> wx.Window:
    """Control completo al que pertenece el que tiene el foco (p. ej. un número con botones)."""
    padre = control.GetParent()
    while isinstance(padre, wx.Control) and not isinstance(padre, wx.StaticBox):
        control, padre = padre, padre.GetParent()
    return control


def _descendientes(ventana: wx.Window) -> Iterator[wx.Window]:
    for hija in ventana.GetChildren():
        if not isinstance(hija, (Tira, wx.TopLevelWindow)):
            yield hija
            yield from _descendientes(hija)


class GestorApariencia:
    """Guarda la apariencia actual y la aplica a las ventanas que se le dan con `preparar`.

    Toda ventana o diálogo propio debe pasar por `preparar` antes de mostrarse.
    Los controles con método `poner_apariencia` se dibujan ellos mismos.
    """

    def __init__(self, al_cambiar: Callable[[Apariencia], None]) -> None:
        self.actual = Apariencia()
        self._al_cambiar = al_cambiar
        self._anillos: dict[wx.TopLevelWindow, Anillo] = {}
        self._oscuro_al_abrir: bool | None = None

    def activar_oscuro(self, aplicacion: wx.App, tema: Tema) -> None:
        """Modo oscuro nativo. Solo funciona antes de crear la primera ventana."""
        if not hasattr(aplicacion, "MSWEnableDarkMode"):
            return
        self._oscuro_al_abrir = tema in _TEMAS_OSCUROS
        if tema is not Tema.CLARO and not contraste_alto():
            aplicacion.MSWEnableDarkMode(_OSCURO_SIEMPRE if self._oscuro_al_abrir else _OSCURO_AUTOMATICO)

    def limitaciones(self, apariencia: Apariencia) -> str:
        """Qué parte de la apariencia no se ve todavía o no se puede aplicar; vacío si nada."""
        if contraste_alto():
            return (
                _("Windows tiene activado el contraste alto: se usan sus colores "
                  "y los elegidos aquí quedan desactivados.")
            )
        oscuro = apariencia.tema in _TEMAS_OSCUROS
        if self._oscuro_al_abrir is None:
            return _("Los menús y algunos controles seguirán claros.") if oscuro else ""
        if oscuro != self._oscuro_al_abrir:
            return _("Los menús y las barras de desplazamiento cambiarán al volver a abrir el programa.")
        return ""

    def paleta(self, apariencia: Apariencia) -> Paleta:
        return apariencia.paleta(paleta_sistema(), contraste_alto())

    def preparar(self, ventana: wx.TopLevelWindow) -> None:
        """Aplica la apariencia a una ventana nueva y la mantiene al día hasta que se destruya."""
        self._anillos[ventana] = Anillo(ventana)
        ventana.Bind(wx.EVT_CHILD_FOCUS, self._al_enfocar)
        if isinstance(ventana, wx.Dialog):  # barras de desplazamiento si no cabe y no las tiene
            propias = any(isinstance(c, wx.ScrolledWindow) and c.GetSizer() for c in ventana.GetChildren())
            ventana.EnableLayoutAdaptation(not propias)
        self._aplicar(ventana)

    def poner(self, apariencia: Apariencia) -> None:
        """Cambia la apariencia de todas las ventanas abiertas."""
        self.actual = apariencia
        self.refrescar()
        self._al_cambiar(apariencia)

    def cambiar_letra(self, pasos: int) -> str:
        """Letra más grande o más pequeña; con 0, la normal. Devuelve el anuncio."""
        nueva = self.actual.con_letra(pasos) if pasos else replace(self.actual, letra_pct=LETRA_MIN)
        self.poner(nueva)
        return _("Tamaño de letra: {n} %").format(n=nueva.letra_pct)

    def refrescar(self) -> None:
        """Vuelve a aplicar la apariencia, por ejemplo si cambian los colores de Windows."""
        # Una ventana ya destruida por wx vale False.
        self._anillos = {v: anillo for v, anillo in self._anillos.items() if v}
        for ventana in self._anillos:
            self._aplicar(ventana)

    def anillo(self, padre: wx.Window) -> Anillo:
        """Indicador de foco suelto, para la muestra del diálogo."""
        anillo = Anillo(padre)
        self.configurar(anillo)
        return anillo

    def configurar(self, anillo: Anillo) -> None:
        """Pone al indicador el grosor, el color y el estilo actuales."""
        paleta = self.paleta(self.actual)
        discontinua = self.actual.foco_estilo is EstiloFoco.DISCONTINUO
        anillo.configurar(
            self.actual.foco_grosor, wx.Colour(paleta.foco), wx.Colour(paleta.fondo), discontinua)

    def _fuente(self) -> wx.Font:
        fuente = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        nombre = self.actual.tipo_letra
        if nombre and wx.FontEnumerator.IsValidFacename(nombre):
            fuente.SetFaceName(nombre)
        fuente.SetFractionalPointSize(fuente.GetFractionalPointSize() * self.actual.letra_pct / LETRA_MIN)
        return fuente

    def _aplicar(self, ventana: wx.TopLevelWindow) -> None:
        paleta, fuente = self.paleta(self.actual), self._fuente()
        propio = self.actual.tema is not Tema.SISTEMA and not contraste_alto()
        fondo = wx.Colour(paleta.fondo) if propio else wx.NullColour
        texto = wx.Colour(paleta.texto) if propio else wx.NullColour
        ventana.Freeze()
        try:
            for control in (ventana, *_descendientes(ventana)):
                control.SetFont(fuente)
                control.SetBackgroundColour(fondo)
                control.SetForegroundColour(texto)
                self._ajustar_minimo(control)
                if hasattr(control, "poner_apariencia"):
                    control.poner_apariencia(self.actual, paleta)
                if control.GetSizer() is not None:
                    self._reservar_foco(control.GetSizer())
            self.configurar(self._anillos[ventana])
            self.ajustar_tamano(ventana)
        finally:
            ventana.Thaw()
        ventana.Refresh()

    def _ajustar_minimo(self, control: wx.Window) -> None:
        """Las listas y textos con tamaño mínimo fijo crecen con la letra."""
        if not isinstance(control, (wx.ListBox, wx.TextCtrl)):
            return
        if not hasattr(control, "minimo_original"):
            control.minimo_original = control.GetMinSize()
        minimo = [
            medida * self.actual.letra_pct // LETRA_MIN if medida > 0 else medida
            for medida in control.minimo_original
        ]
        control.SetMinSize(minimo)

    def _reservar_foco(self, disposicion: wx.Sizer) -> None:
        """Deja sitio alrededor de cada control para que el foco no tape nada."""
        for elemento in disposicion.GetChildren():
            if elemento.IsSizer():
                self._reservar_foco(elemento.GetSizer())
            elif elemento.IsWindow() and not isinstance(
                elemento.GetWindow(), (wx.StaticText, wx.StaticBox, wx.Panel)
            ):
                elemento.SetFlag(elemento.GetFlag() | wx.ALL)
                elemento.SetBorder(self.actual.foco_grosor + 2)

    @staticmethod
    def ajustar_tamano(ventana: wx.TopLevelWindow) -> None:
        """Ventana con sitio para su contenido, sin salirse de la pantalla."""
        barra = wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X, ventana)
        exteriores = []
        # De dentro afuera: el tamaño de un panel depende de los que contiene.
        for control in reversed(list(_descendientes(ventana))):
            if not isinstance(control, wx.ScrolledWindow) or control.GetSizer() is None:
                continue
            contenido = control.GetSizer().GetMinSize()
            if control.GetParent() is ventana:
                exteriores.append(control)
                control.SetMinSize((contenido.Width + barra, contenido.Height + barra))
            else:
                control.SetMinSize((contenido.Width + barra, -1))
            control.FitInside()
        if ventana.GetSizer() is None:
            return
        area = wx.Display(max(0, wx.Display.GetFromWindow(ventana))).GetClientArea()
        necesario = ventana.ClientToWindowSize(ventana.GetSizer().GetMinSize())
        if not isinstance(ventana, wx.Dialog):  # la principal crece, pero no encoge
            necesario.IncTo(ventana.GetSize())
        necesario.DecTo(area.GetSize())
        for exterior in exteriores:  # si no cabe entero, se desplaza
            exterior.SetMinSize(wx.DefaultSize)
        if ventana.IsMaximized():
            ventana.Layout()
            return
        ventana.SetMinSize(wx.DefaultSize)
        ventana.SetSize(necesario)
        if ventana.IsShown() and not area.Contains(ventana.GetRect()):
            x, y = ventana.GetPosition()
            ventana.Move(
                max(area.Left, min(x, area.Right + 1 - necesario.Width)),
                max(area.Top, min(y, area.Bottom + 1 - necesario.Height)))
        ventana.Layout()

    def _al_enfocar(self, evento: wx.ChildFocusEvent) -> None:
        evento.Skip()
        control = evento.GetWindow()
        raiz = wx.GetTopLevelParent(control)
        # El evento llega también por cada contenedor: solo interesa el control final.
        if raiz in self._anillos and not control.IsTopLevel() and wx.Window.FindFocus() is control:
            self._anillos[raiz].rodear(control_visible(control))
