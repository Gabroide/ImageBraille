"""Panel «Revisión»: puntuación, perfil de lector y lista de hallazgos."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import wx

from imabraille.gui.teclas import es_intro
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.legibilidad.perfiles import NOMBRES
from imabraille.nucleo.legibilidad.reglas import Hallazgo
from imabraille.nucleo.legibilidad.resumen import Legibilidad
from imabraille.nucleo.malla import MallaPuntos

_PERFILES = list(NOMBRES)


def punto_de(hallazgo: Hallazgo, malla: MallaPuntos) -> tuple[int, int] | None:
    """El punto de la zona más cercano a su centro. None si la zona es toda la página."""
    zona = hallazgo.zona
    if (zona.fila0, zona.columna0, zona.fila1, zona.columna1) == (
        0, 0, malla.filas - 1, malla.columnas - 1
    ):
        return None
    centro = np.array(((zona.fila0 + zona.fila1) / 2, (zona.columna0 + zona.columna1) / 2))
    dentro = np.argwhere(
        malla.matriz[zona.fila0:zona.fila1 + 1, zona.columna0:zona.columna1 + 1])
    if not len(dentro):
        return int(centro[0]), int(centro[1])
    puntos = dentro + (zona.fila0, zona.columna0)
    fila, columna = puntos[np.abs(puntos - centro).sum(axis=1).argmin()]
    return int(fila), int(columna)


def texto_hallazgo(hallazgo: Hallazgo, malla: MallaPuntos) -> str:
    """«Error: zona saturada de puntos, fila 40 columna 22; propuesta: simplificar»."""
    mensaje, punto = traducir(hallazgo.mensaje).rstrip("."), punto_de(hallazgo, malla)
    datos = {
        "severidad": _(hallazgo.severidad.value).capitalize(),
        "mensaje": mensaje[:1].lower() + mensaje[1:], "propuesta": traducir(hallazgo.accion.texto)}
    if punto is None:
        return _("{severidad}: {mensaje}; propuesta: {propuesta}").format(**datos)
    return _("{severidad}: {mensaje}, fila {fila} columna {columna}; propuesta: {propuesta}").format(
        **datos, fila=punto[0] + 1, columna=punto[1] + 1)


@dataclass
class RecorridoHallazgos:
    """Hallazgos y el elegido. El recorrido es circular y sigue donde estaba al corregir uno."""

    hallazgos: Sequence[Hallazgo] = ()
    posicion: int | None = None  # del elegido
    _hueco: int = 0  # sitio del que se ha corregido, si ya no hay ninguno elegido

    @property
    def elegido(self) -> Hallazgo | None:
        return None if self.posicion is None else self.hallazgos[self.posicion]

    def poner(self, hallazgos: Sequence[Hallazgo]) -> None:
        """Cambia la lista. Si el elegido sigue en ella, lo mantiene; si no, no elige otro."""
        elegido = self.elegido
        if self.posicion is not None:
            self._hueco = self.posicion
        self.hallazgos = hallazgos
        self.posicion = next((n for n, h in enumerate(hallazgos) if h == elegido), None)

    def elegir(self, posicion: int) -> None:
        self.posicion = posicion

    def mover(self, sentido: int) -> Hallazgo | None:
        """Elige el siguiente (1) o el anterior (-1). None si no hay ninguno."""
        if not self.hallazgos:
            return None
        if self.posicion is not None:
            destino = self.posicion + sentido
        else:
            destino = self._hueco if sentido > 0 else self._hueco - 1
        self.posicion = destino % len(self.hallazgos)
        return self.elegido


class PanelRevision(wx.Panel):
    """Muestra una revisión. `al_elegir` y `al_aplicar` actúan sobre el hallazgo del recorrido."""

    def __init__(
        self, padre: wx.Window, al_elegir: Callable[[], None], al_aplicar: Callable[[], None],
        al_cambiar_perfil: Callable[[str], None],
    ) -> None:
        super().__init__(padre, name=_("Panel de revisión"))
        self.recorrido = RecorridoHallazgos()
        self._al_elegir = al_elegir
        caja = wx.StaticBoxSizer(wx.VERTICAL, self, _("Revisión de legibilidad"))
        contenedor = caja.GetStaticBox()
        self.puntuacion = wx.StaticText(contenedor)
        caja.Add(self.puntuacion, 0, wx.ALL, 2)
        # Cada etiqueta se crea justo antes de su control para que NVDA la lea.
        caja.Add(
            wx.StaticText(contenedor, label=_("Hallazgos (Entrar aplica la propuesta):")), 0,
            wx.ALL, 2)
        self.lista = wx.ListBox(contenedor, size=(320, 80))
        caja.Add(self.lista, 1, wx.EXPAND | wx.ALL, 2)
        fila = wx.BoxSizer(wx.HORIZONTAL)
        fila.Add(
            wx.StaticText(contenedor, label=_("Perfil de lector:")), 0,
            wx.ALIGN_CENTRE_VERTICAL | wx.ALL, 2)
        self.perfil = wx.Choice(contenedor, choices=[_(n).capitalize() for n in NOMBRES.values()])
        fila.Add(self.perfil, 0, wx.ALL, 2)
        self.aplicar = wx.Button(contenedor, label=_("Aplicar la propuesta"))
        fila.Add(self.aplicar, 0, wx.ALL, 2)
        caja.Add(fila, 0, wx.EXPAND)
        self.aviso = Aviso(contenedor)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(caja)
        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self._elegir())
        self.lista.Bind(
            wx.EVT_CHAR_HOOK, lambda e: al_aplicar() if es_intro(e) else e.Skip())
        self.aplicar.Bind(wx.EVT_BUTTON, lambda _e: al_aplicar())
        self.perfil.Bind(
            wx.EVT_CHOICE, lambda _e: al_cambiar_perfil(_PERFILES[self.perfil.GetSelection()]))

    def _elegir(self) -> None:
        self.recorrido.elegir(self.lista.GetSelection())
        self._al_elegir()

    def con_foco(self) -> bool:
        """Si el foco está en alguno de sus controles."""
        enfocado = wx.Window.FindFocus()
        return enfocado is not None and self.IsDescendant(enfocado)

    def poner_perfil(self, clave: str) -> None:
        self.perfil.SetSelection(_PERFILES.index(clave))

    def vaciar(self, texto: str) -> None:
        """Quita los hallazgos; `texto` dice por qué no los hay."""
        self.recorrido = RecorridoHallazgos()
        self.lista.Clear()
        self.puntuacion.SetLabelText(texto)
        self.aviso.avisar("")

    def mostrar(
        self, hallazgos: Sequence[Hallazgo], legibilidad: Legibilidad, malla: MallaPuntos
    ) -> None:
        """Pone una revisión nueva sin perder el hallazgo elegido, si sigue en ella."""
        self.recorrido.poner(hallazgos)
        self.lista.Set([texto_hallazgo(h, malla) for h in hallazgos])
        self.marcar()
        self.puntuacion.SetLabelText(traducir(legibilidad.texto()))

    def marcar(self) -> None:
        """Señala en la lista el hallazgo elegido en el recorrido."""
        posicion = self.recorrido.posicion
        self.lista.SetSelection(wx.NOT_FOUND if posicion is None else posicion)

    def avisar(self, texto: str) -> None:
        """Muestra el texto y lo anuncia, aunque sea el mismo que antes."""
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.aviso.Wrap(max(320, self.GetClientSize().Width - 20))
        self.Layout()
