"""Modo exploración: recorrer la curva con el teclado y oír sus valores."""

from collections.abc import Callable, Mapping
from enum import Enum

import wx

from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.editor import Editor
from imabraille.gui.menus import Elemento
from imabraille.i18n import _, interfaz
from imabraille.nucleo.funciones.estado import GraficaTerminada
from imabraille.nucleo.funciones.recorrido import Anuncio, RecorridoGrafica, TipoPaso
from imabraille.nucleo.funciones.textos import Escritura

_CASILLA = "exploracion"


class Exploracion:
    """Lleva el cursor de la vista por la curva. Mientras está activa, usa las flechas.

    Los anuncios van en el idioma de la interfaz.
    """

    def __init__(
        self, ventana: wx.Frame, editor: Editor, terminada: GraficaTerminada, escritura: Escritura
    ) -> None:
        self.activa = False
        self._ventana, self._editor, self._vista = ventana, editor, editor.vista
        self._escala = terminada.grafica.escala
        self.al_mover: Callable[[RecorridoGrafica], None] = lambda _recorrido: None
        self.recorrido = RecorridoGrafica(
            terminada.grafica, terminada.estudios, interfaz(), escritura)
        self._tipo, self._escrito = TipoPaso.DECIMA, ""
        self._casillas: Mapping[str | Enum, wx.MenuItem] = {}
        r = self.recorrido
        # Con Control y sin él.
        self._teclas = {
            (wx.WXK_RIGHT, False): r.avanzar, (wx.WXK_LEFT, False): r.retroceder,
            (wx.WXK_RIGHT, True): r.siguiente_notable, (wx.WXK_LEFT, True): r.anterior_notable,
            (wx.WXK_DOWN, False): lambda: r.cambiar_funcion(1),
            (wx.WXK_UP, False): lambda: r.cambiar_funcion(-1),
            (wx.WXK_HOME, False): r.ir_al_inicio, (wx.WXK_END, False): r.ir_al_final,
        }
        # Después del editor: así recibe antes las teclas.
        self._vista.Bind(wx.EVT_KEY_DOWN, self._tecla)

    def menu(self) -> list[Elemento]:
        """Elementos del menú Explorar."""
        return [
            (_CASILLA, _("&Modo exploración\tF8"), lambda _e: self.alternar()),
            (wx.ID_ANY, _("&Repetir el anuncio\tCtrl+I"), lambda _e: self.repetir()),
            (wx.ID_ANY, _("&Leer el resumen del estudio\tCtrl+R"), lambda _e: self.leer_resumen()),
            None,
        ] + [
            (tipo, _("Paso: {paso}").format(paso=_(tipo.value)) + (
                "…" if tipo is TipoPaso.OTRO else ""),
             lambda _e, t=tipo: self.elegir_paso(t))
            for tipo in TipoPaso
        ]

    def poner_casillas(self, casillas: Mapping[str | Enum, wx.MenuItem]) -> None:
        """Recibe los elementos creados con `menu`, para marcar los que están elegidos."""
        self._casillas = casillas

    def alternar(self) -> None:
        """Entra en el modo o sale de él."""
        self.activa = not self.activa
        self._casillas[_CASILLA].Check(self.activa)
        self._vista.SetFocus()
        if self.activa:
            self._editor.al_enfocar = lambda: self.recorrido.anunciar().texto
            self._editor.al_cambiar_resultado()  # quita la selección
            self._mostrar(self.recorrido.anunciar(), _("Modo exploración.") + " ")
        else:
            self._editor.al_enfocar = self._editor.posicion
            self._vista.al_cambiar()  # la marca del recorrido ya no se ve
            self._editor.voz.anunciar(
                _("Modo edición de puntos.") + " " + self._editor.posicion())

    def repetir(self) -> None:
        """Vuelve a leer el punto actual, de la curva o de la malla."""
        self._editor.voz.anunciar(self._editor.al_enfocar())

    def leer_resumen(self) -> None:
        """Lee lo principal del estudio de la función activa."""
        self._editor.voz.anunciar(self.recorrido.resumen())

    def elegir_paso(self, tipo: TipoPaso) -> None:
        """Cambia el paso; si es otro valor, lo pide. Al cancelar, todo queda como estaba."""
        escrito: str | None = self._escrito
        while True:
            if tipo is TipoPaso.OTRO:
                escrito = self._pedir_paso(escrito)
            if escrito is None:
                self._casillas[self._tipo].Check()
                return
            try:
                anuncio = self.recorrido.poner_paso(tipo, escrito)
                break
            except ValueError as error:
                mostrar_error(self._ventana, _("Paso no válido"), error)
        self._tipo, self._escrito = tipo, escrito
        # Después del anuncio de posición que hace el editor al recuperar el foco.
        wx.CallAfter(self._editor.voz.anunciar, anuncio)

    def _pedir_paso(self, escrito: str) -> str | None:
        with wx.TextEntryDialog(
            self._ventana, _("Cuánto avanza x en cada paso, por ejemplo 0,25 o 1/3:"),
            _("Paso de la exploración"), escrito,
        ) as dialogo:
            return dialogo.GetValue() if dialogo.ShowModal() == wx.ID_OK else None

    def _mostrar(self, anuncio: Anuncio, aviso: str = "") -> None:
        cursor = self._escala.a_punto(*self.recorrido.punto, self._vista.malla)
        self._vista.cursor = cursor
        self._vista.mostrar_punto(*cursor)
        self._editor.voz.anunciar(aviso + anuncio.texto)
        self.al_mover(self.recorrido)

    def _tecla(self, evento: wx.KeyEvent) -> None:
        mover = self._teclas.get((evento.GetKeyCode(), evento.ControlDown()))
        if not self.activa:
            evento.Skip()
        elif mover is not None:
            self._mostrar(mover())
        elif evento.GetKeyCode() == wx.WXK_ESCAPE:
            self.alternar()
        else:
            evento.Skip()
