"""Editor de puntos sobre la vista: cursor, selección y borrado con teclado y ratón."""

from collections.abc import Callable
from dataclasses import replace
from enum import Enum

import wx

from imabraille.gui.teclas import es_intro
from imabraille.gui.vista import Vista
from imabraille.gui.voz import Voz
from imabraille.i18n import N_, _, interfaz
from imabraille.nucleo.cursor import (
    anuncio_cambio,
    anuncio_posicion,
    anuncio_seleccion,
    entorno_3x3,
    siguiente_punto,
)
from imabraille.nucleo.edicion import CapaEdicion
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.proceso import Proceso, Resultado

Punto = tuple[int, int]
_DIRECCIONES = {wx.WXK_LEFT: (0, -1), wx.WXK_RIGHT: (0, 1), wx.WXK_UP: (-1, 0), wx.WXK_DOWN: (1, 0)}


class Modo(Enum):
    """Qué hace el clic del ratón."""

    SELECCION = N_("selección")
    LAPIZ = N_("lápiz")
    BORRADOR = N_("borrador")


class Editor:
    """Gestiona el cursor de la vista y aplica la edición manual al momento.

    `obtener` da el proceso y el resultado actuales; `al_editar` recibe el
    resultado con la malla editada nueva.
    """

    def __init__(
        self,
        vista: Vista,
        obtener: Callable[[], tuple[Proceso | None, Resultado | None]],
        al_editar: Callable[[Resultado], None],
        estado: Callable[[str], None],
    ) -> None:
        self.vista = vista
        self.modo = Modo.SELECCION
        self.breves = False  # anuncios breves o detallados
        self.voz = Voz(vista, estado)
        self.al_enfocar = self.posicion  # texto que se anuncia al llegar a la vista
        # Los pone la revisión de legibilidad: Intro y las propuestas que cambian opciones.
        self.al_intro: Callable[[], None] = lambda: None
        self.deshacer_propuesta: Callable[[], bool] = lambda: False
        self._obtener = obtener
        self._al_editar = al_editar
        self._ancla: Punto | None = None
        self._arrastre: set[Punto] | None = None
        vista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        vista.Bind(wx.EVT_LEFT_DOWN, self._pulsar)
        vista.Bind(wx.EVT_MOTION, self._arrastrar)
        vista.Bind(wx.EVT_LEFT_UP, self._soltar)
        vista.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda _e: self._cancelar_arrastre())
        vista.Bind(wx.EVT_CONTEXT_MENU, self._menu_contextual)
        vista.Bind(wx.EVT_SET_FOCUS, self._al_enfocar)

    # Estado.
    @property
    def resultado(self) -> Resultado | None:
        return self._obtener()[1]

    def al_cambiar_resultado(self) -> None:
        """Ajusta el cursor a la malla nueva."""
        malla = self.vista.malla
        if malla is None:
            return
        fila, columna = self.vista.cursor or (0, 0)
        self.vista.cursor = (min(fila, malla.filas - 1), min(columna, malla.columnas - 1))
        self._quitar_seleccion()
        self.vista.Refresh()

    def posicion(self) -> str:
        proceso, resultado = self._obtener()
        if resultado is None or proceso is None or self.vista.cursor is None:
            return _("Sin puntos. Abra una imagen con Control+O.")
        punto = self.vista.cursor
        numeros = {linea.identificador: n for n, linea in enumerate(resultado.detectadas, 1)}
        lineas = [numeros[i] for i in resultado.conversion.origen.get(punto, ()) if i in numeros]
        anadido = punto in proceso.edicion.anadidos and not resultado.conversion.malla.tiene(*punto)
        return anuncio_posicion(
            *punto, resultado.malla.tiene(*punto), lineas, anadido, self.breves, interfaz())

    def poner_modo(self, modo: Modo) -> None:
        self.modo = modo
        self.voz.anunciar(_("Modo {modo}").format(modo=_(modo.value)))

    # Movimiento y selección.
    def mover(self, fila: int, columna: int, seleccionar: bool = False, aviso: str = "") -> None:
        malla = self.vista.malla
        if malla is None or self.vista.cursor is None:
            return
        destino = (min(max(fila, 0), malla.filas - 1), min(max(columna, 0), malla.columnas - 1))
        if destino != (fila, columna):
            aviso = _("Borde de la malla.") + " "
        if seleccionar:
            self._ancla = self._ancla or self.vista.cursor
            self.vista.seleccion = (self._ancla, destino)
        else:
            self._quitar_seleccion()
        self.vista.cursor = destino
        self.vista.mostrar_punto(*destino)
        texto = aviso + self.posicion()
        if self.vista.seleccion is not None:
            texto += ". " + anuncio_seleccion(malla.matriz, *self.vista.seleccion, interfaz())
        self.voz.anunciar(texto)

    def situar(self, punto: Punto) -> None:
        """Lleva el cursor a un punto sin anunciarlo."""
        self._quitar_seleccion()
        self.vista.cursor = punto
        self.vista.mostrar_punto(*punto)

    def _quitar_seleccion(self) -> None:
        self._ancla = None
        self.vista.seleccion = None

    def leer_entorno(self) -> None:
        if self.vista.malla is not None and self.vista.cursor is not None:
            self.voz.anunciar(
                entorno_3x3(self.vista.malla.matriz, *self.vista.cursor, interfaz()))

    # Acciones de edición.
    def editar(self, accion: Callable[[CapaEdicion, MallaPuntos], object]) -> None:
        """Hace un cambio en la capa de edición, lo muestra y lo anuncia."""
        proceso, resultado = self._obtener()
        if proceso is None or resultado is None or self.vista.cursor is None:
            return
        antes = resultado.malla.contar()
        accion(proceso.edicion, resultado.conversion.malla)
        nuevo = replace(resultado, malla=proceso.edicion.aplicar(resultado.conversion.malla))
        self._al_editar(nuevo)
        self.vista.Refresh()
        self._anunciar_cambio(antes, nuevo.malla.contar())

    def _anunciar_cambio(self, antes: int, despues: int) -> None:
        self.voz.anunciar(f"{anuncio_cambio(antes, despues, interfaz())}. {self.posicion()}")

    def alternar(self) -> None:
        """Pone el punto del cursor si no está; si está, lo quita."""
        if self.vista.malla is None or self.vista.cursor is None:
            return
        punto = self.vista.cursor
        if self.vista.malla.tiene(*punto):
            self.editar(lambda capa, _g: capa.borrar(*punto))
        else:
            self.editar(lambda capa, _g: capa.poner(*punto))

    def borrar(self) -> None:
        """Borra la selección o, si no la hay, el punto del cursor."""
        seleccion, punto = self.vista.seleccion, self.vista.cursor
        if seleccion is not None:
            (f0, c0), (f1, c1) = seleccion
            self._quitar_seleccion()
            self.editar(lambda capa, generada: capa.borrar_rectangulo(generada, f0, c0, f1, c1))
        elif punto is not None and self.vista.malla is not None and self.vista.malla.tiene(*punto):
            self.editar(lambda capa, _g: capa.borrar(*punto))
        else:
            self._anunciar_cambio(0, 0)

    def borrar_trazo(self) -> None:
        punto = self.vista.cursor
        if punto is not None:
            self.editar(lambda capa, generada: capa.borrar_grupo(generada, *punto))

    def borrar_aislados(self) -> None:
        """Respeta los puntos de las tramas, que suelen estar sueltos."""
        resultado = self._obtener()[1]
        if resultado is not None:
            trama = resultado.texturas.puntos
            self.editar(lambda capa, generada: capa.borrar_aislados(generada, trama))

    def deshacer(self, deshacer: bool = True) -> None:
        """Deshace (o rehace) la última operación."""
        proceso = self._obtener()[0]
        if proceso is None:
            return
        capa = proceso.edicion
        if deshacer and self.deshacer_propuesta():
            return
        if not (capa.puede_deshacer if deshacer else capa.puede_rehacer):
            self.voz.anunciar(_("No hay nada que deshacer.") if deshacer else _("No hay nada que rehacer."))
            return
        self.editar(lambda c, _g: c.deshacer() if deshacer else c.rehacer())

    # Eventos.
    def _tecla(self, evento: wx.KeyEvent) -> None:
        codigo, cursor = evento.GetKeyCode(), self.vista.cursor
        if cursor is None or self.vista.malla is None:
            evento.Skip()
            return
        if codigo in _DIRECCIONES:
            df, dc = _DIRECCIONES[codigo]
            if evento.ControlDown():
                destino = siguiente_punto(self.vista.malla.matriz, *cursor, df, dc)
                if destino is None:
                    self.voz.anunciar(_("No hay más puntos en esa dirección"))
                else:
                    self.mover(*destino)
            else:
                self.mover(cursor[0] + df, cursor[1] + dc, evento.ShiftDown())
        elif codigo in (wx.WXK_HOME, wx.WXK_END):
            columna = 0 if codigo == wx.WXK_HOME else self.vista.malla.columnas - 1
            self.mover(cursor[0], columna, evento.ShiftDown())
        elif codigo == wx.WXK_SPACE:
            self.alternar()
        elif es_intro(evento):
            self.al_intro()
        elif codigo == wx.WXK_DELETE:
            self.borrar_trazo() if evento.ControlDown() else self.borrar()
        elif codigo == wx.WXK_ESCAPE and self.vista.seleccion is not None:
            self._quitar_seleccion()
            self.vista.Refresh()
            self.voz.anunciar(_("Selección quitada"))
        else:
            evento.Skip()

    def _al_enfocar(self, evento: wx.FocusEvent) -> None:
        evento.Skip()
        wx.CallAfter(lambda: self.voz.anunciar(self.al_enfocar()))

    def _pulsar(self, evento: wx.MouseEvent) -> None:
        self.vista.SetFocus()
        punto = self.vista.punto_en(*evento.GetPosition())
        if punto is None or self.vista.cursor is None:
            return
        self.mover(*punto)
        if self.modo is Modo.LAPIZ:
            self.alternar()
            return
        self._ancla = punto
        self._arrastre = {punto}
        self.vista.CaptureMouse()

    def _arrastrar(self, evento: wx.MouseEvent) -> None:
        if self._arrastre is None or not evento.Dragging():
            return
        punto = self.vista.punto_en(*evento.GetPosition())
        if punto is None:
            return
        self._arrastre.add(punto)
        self.vista.cursor = punto
        if self.modo is Modo.SELECCION:
            self.vista.seleccion = (self._ancla, punto)
        self.vista.Refresh()

    def _soltar(self, _evento: wx.MouseEvent) -> None:
        if self._arrastre is None:
            return
        malla = self.vista.malla
        puntos = {p for p in self._arrastre if malla is not None and malla.tiene(*p)}
        self._cancelar_arrastre()
        if self.modo is Modo.BORRADOR:
            self.editar(lambda capa, _g: capa.borrar_varios(puntos))
        elif self.vista.seleccion is not None and self.vista.seleccion[0] != self.vista.seleccion[1]:
            self.mover(*self.vista.cursor, seleccionar=True)
        else:
            self._quitar_seleccion()

    def _cancelar_arrastre(self) -> None:
        self._arrastre = None
        if self.vista.HasCapture():
            self.vista.ReleaseMouse()

    def _menu_contextual(self, evento: wx.ContextMenuEvent) -> None:
        posicion = evento.GetPosition()
        if posicion != wx.DefaultPosition:
            punto = self.vista.punto_en(*self.vista.ScreenToClient(posicion))
            if punto is not None:
                self.mover(*punto)
        if self.vista.cursor is None:
            return
        menu = wx.Menu()
        elementos = [
            (_("Borrar &trazo conectado\tCtrl+Supr"), self.borrar_trazo, True),
            (_("&Borrar selección\tSupr"), self.borrar, self.vista.seleccion is not None),
            (_("&Leer entorno\tCtrl+E"), self.leer_entorno, True),
        ]
        for texto, accion, activo in elementos:
            item = menu.Append(wx.ID_ANY, texto)
            item.Enable(activo)
            menu.Bind(wx.EVT_MENU, lambda _e, a=accion: a(), item)
        self.vista.PopupMenu(menu)
        menu.Destroy()
