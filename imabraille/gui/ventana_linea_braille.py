"""Ventana que muestra la malla en braille de 8 puntos, para leerla en una línea braille."""

from typing import TYPE_CHECKING

import wx

from imabraille.gui.editor import Editor
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.menus import menu_accesibilidad, poner_menus
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz
from imabraille.nucleo.braille.ocho_puntos import (
    CELDAS_MAX,
    CELDAS_MIN,
    Bloques,
    bloques_de,
    texto_de_bloque,
)

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_ESPERA_MS = 100
_SIN_PUNTOS = _("No hay puntos que mostrar.")
_AYUDA = (
    _("Si la línea braille no muestra los puntos, elija en NVDA una tabla de salida "
    "que admita los patrones braille Unicode.")
)


class VentanaLineaBraille(wx.Frame):
    """Sigue al cursor del editor y lo mueve con el del texto. No cambia los puntos.

    El estado es el cursor de la vista: el texto, el bloque y el cursor salen de él.
    """

    def __init__(self, padre: wx.Frame, editor: Editor, principal: "Ventana") -> None:
        super().__init__(padre, title=_("Línea braille - ImaBraille"), size=(900, 750))
        # Las órdenes de esta ventana no deben llegar a la de la vista.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._editor, self._principal = editor, principal
        self._mostrado = ""
        self._horizontal = 0  # bloque que se muestra
        self._insercion = 0  # última posición conocida del cursor del texto
        self.CreateStatusBar(2)
        self._crear_menus()
        panel = wx.Panel(self)
        # Cada etiqueta, justo antes de su control: NVDA necesita ese orden.
        etiqueta_ancho = wx.StaticText(panel, label=_("&Celdas de la línea braille:"))
        self.ancho = wx.SpinCtrl(
            panel, min=CELDAS_MIN, max=CELDAS_MAX, initial=principal.archivo.celdas_linea)
        etiqueta_texto = wx.StaticText(panel, label=_("&Dibujo en braille de 8 puntos:"))
        self.texto = wx.TextCtrl(
            panel, size=(400, 300), style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP)
        self.aviso = Aviso(panel)
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(etiqueta_ancho, 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
        disposicion.Add(self.ancho, 0, wx.ALL, 4)
        disposicion.Add(etiqueta_texto, 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
        disposicion.Add(self.texto, 1, wx.EXPAND | wx.ALL, 4)
        disposicion.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 4)
        disposicion.Add(wx.StaticText(panel, label=_AYUDA), 0, wx.ALL, 4)
        panel.SetSizer(disposicion)
        exterior = wx.BoxSizer(wx.VERTICAL)
        exterior.Add(panel, 1, wx.EXPAND)
        self.SetSizer(exterior)
        principal.apariencia.preparar(self)
        self.ancho.Bind(wx.EVT_SPINCTRL, self._al_cambiar_ancho)
        self.texto.Bind(wx.EVT_KEY_DOWN, self._tecla)
        # Los botones de la línea braille mueven el cursor sin pasar por el teclado:
        # wx no avisa, así que hay que mirar la posición cada poco.
        self._reloj = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self._seguir_texto(), self._reloj)
        # También si se cierra la ventana de la vista. El aviso del marco llega tarde.
        self.texto.Bind(wx.EVT_WINDOW_DESTROY, self._al_destruir)
        editor.vista.al_cambiar.append(self._actualizar)
        self._actualizar()
        self._reloj.Start(_ESPERA_MS)
        self.texto.SetFocus()

    def _crear_menus(self) -> None:
        gestor = self._principal.apariencia
        poner_menus(self, {
            _("&Bloque"): [
                (wx.ID_ANY, _("A la &derecha\tCtrl+Right"), lambda _e: self.desplazar(0, 1)),
                (wx.ID_ANY, _("A la &izquierda\tCtrl+Left"), lambda _e: self.desplazar(0, -1)),
                (wx.ID_ANY, _("A&bajo\tCtrl+Down"), lambda _e: self.desplazar(1, 0)),
                (wx.ID_ANY, _("&Arriba\tCtrl+Up"), lambda _e: self.desplazar(-1, 0)),
                None,
                (wx.ID_CLOSE, _("&Cerrar la ventana\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: self._principal.elegir_apariencia(self), lambda: elegir_idioma(self, self._principal),
                lambda pasos: self._avisar(gestor.cambiar_letra(pasos))),
        })

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self.aviso.avisar(texto)
        self.Layout()

    def _lugar(self) -> tuple[Bloques, tuple[int, int]] | None:
        """Reparto de la malla y punto del cursor, o None si no hay malla."""
        malla = self._editor.vista.malla
        if malla is None:
            return None
        # Al cambiar de malla, el cursor puede quedar fuera hasta que el editor lo ajusta.
        fila, columna = self._editor.vista.cursor or (0, 0)
        punto = min(fila, malla.filas - 1), min(columna, malla.columnas - 1)
        return bloques_de(malla, self._principal.archivo.celdas_linea), punto

    def _actualizar(self) -> None:
        """Muestra el bloque del cursor de la vista y pone en él el del texto."""
        lugar = self._lugar()
        if lugar is None:
            self._poner_texto("")
            self.SetStatusText(_SIN_PUNTOS, 0)
            self.SetStatusText("", 1)
            return
        bloques, punto = lugar
        self._horizontal = bloques.bloque(punto)[1]
        cambia = self._poner_texto(texto_de_bloque(
            self._editor.vista.malla, bloques.ancho, self._horizontal))
        if cambia or self._punto_del_texto(bloques) != bloques.punto(
            self._horizontal, *bloques.posicion(punto)
        ):
            linea, caracter = bloques.posicion(punto)
            posicion = self.texto.XYToPosition(caracter, linea)
            self.texto.SetInsertionPoint(posicion)
            self.texto.ShowPosition(posicion)
            self._insercion = self.texto.GetInsertionPoint()
        self.SetStatusText(bloques.descripcion(punto, interfaz()), 0)
        self.SetStatusText(_("Cursor: fila {fila}, columna {columna}").format(
            fila=punto[0] + 1, columna=punto[1] + 1), 1)

    def _poner_texto(self, texto: str) -> bool:
        """Cambia el texto solo si es distinto, para no mover el cursor. True si cambia."""
        if texto == self._mostrado:
            return False
        self._mostrado = texto
        self.texto.ChangeValue(texto)
        self._insercion = self.texto.GetInsertionPoint()
        return True

    def _punto_del_texto(self, bloques: Bloques) -> tuple[int, int]:
        """Primer punto de la celda en la que está el cursor del texto."""
        _, caracter, linea = self.texto.PositionToXY(self.texto.GetInsertionPoint())
        return bloques.punto(self._horizontal, linea, caracter)

    def _seguir_texto(self) -> None:
        """Si el usuario ha movido el cursor del texto a otra celda, mueve el de la vista."""
        insercion, lugar = self.texto.GetInsertionPoint(), self._lugar()
        if insercion == self._insercion or lugar is None:
            return
        self._insercion = insercion
        bloques, punto = lugar
        destino = self._punto_del_texto(bloques)
        if destino != bloques.punto(self._horizontal, *bloques.posicion(punto)):
            self._editor.mover(*destino)

    def desplazar(self, vertical: int, horizontal: int) -> None:
        """Pasa al bloque de al lado y dice qué filas y columnas se ven."""
        self._seguir_texto()
        lugar = self._lugar()
        if lugar is None:
            self._avisar(_SIN_PUNTOS)
            return
        bloques, punto = lugar
        destino = bloques.desplazar(punto, vertical, horizontal)
        if destino is None:
            self._avisar(_("No hay más bloques en esa dirección."))
            return
        self._editor.mover(*destino)
        self._avisar(bloques.descripcion(destino, interfaz()))

    def _tecla(self, evento: wx.KeyEvent) -> None:
        """Control+izquierda y derecha no llegan al menú: el texto las usa para saltar palabras."""
        sentido = {wx.WXK_LEFT: -1, wx.WXK_RIGHT: 1}.get(evento.GetKeyCode())
        if sentido is not None and evento.GetModifiers() == wx.MOD_CONTROL:
            self.desplazar(0, sentido)
        else:
            evento.Skip()

    def _al_cambiar_ancho(self, _evento: wx.SpinEvent) -> None:
        self._principal.archivo.celdas_linea = self.ancho.GetValue()
        self._actualizar()

    def _al_destruir(self, evento: wx.WindowDestroyEvent) -> None:
        evento.Skip()
        self._reloj.Stop()
        self._editor.vista.al_cambiar.remove(self._actualizar)


def abrir_linea_braille(padre: wx.Frame, editor: Editor, principal: "Ventana") -> None:
    """Abre la ventana para la vista de `padre`, o vuelve a la que ya está abierta."""
    if editor.vista.malla is None:
        principal.avisar(_SIN_PUNTOS + " " + _(
            "Abra una imagen o, en un documento, pulse Entrar sobre una de las suyas."))
        return
    ventana = next(
        (v for v in padre.GetChildren() if isinstance(v, VentanaLineaBraille)), None)
    if ventana is None:
        ventana = VentanaLineaBraille(padre, editor, principal)
        ventana.Show()
    ventana.Iconize(False)
    ventana.Raise()
