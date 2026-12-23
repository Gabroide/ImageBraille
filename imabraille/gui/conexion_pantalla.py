"""Controles que buscan una pantalla táctil y la conectan."""

from collections.abc import Callable
from enum import Enum, auto
from functools import partial

import wx

from imabraille.gui.aula.controles import agregar, boton
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.i18n import _
from imabraille.nucleo.pantallas.controladores.catalogo import CONTROLADORES
from imabraille.nucleo.pantallas.controladores.modelo import (
    Aparato, Boton, ControladorPantalla, ErrorPantalla, Suceso,
)

_BUSQUEDA_MS = 9000  # el SDK del Dot Pad busca 8 segundos por USB
_CONEXION_MS = 15000


class _Estado(Enum):
    LIBRE = auto()
    BUSCANDO = auto()
    CONECTANDO = auto()
    CONECTADO = auto()


class ConexionPantalla:
    """`al_conectar` se llama al empezar una conexión, y `al_pulsar`, con cada botón del aparato."""

    def __init__(
        self, padre: wx.Window, caja: wx.Sizer, avisar: Callable[[str], None],
        al_conectar: Callable[[], None], al_pulsar: Callable[[Boton], None],
    ) -> None:
        self.controlador: ControladorPantalla | None = None
        self._padre, self._avisar = padre, avisar
        self._al_conectar, self._al_pulsar = al_conectar, al_pulsar
        self._clave, self._estado = "", _Estado.LIBRE
        self._encontrados: list[Aparato] = []
        self._plazo: wx.CallLater | None = None
        self.buscar = boton(padre, caja, _("&Buscar aparatos"), self._buscar)
        self.lista = agregar(padre, caja, _("Aparatos &encontrados:"), wx.Choice)
        self.conectar = boton(padre, caja, _("C&onectar"), self._alternar)

    def poner_aparato(self, clave: str) -> None:
        """Cambia de modelo y suelta el que estuviera conectado."""
        self.cerrar()
        self._clave, self.controlador = clave, None
        self._vaciar()

    def cerrar(self) -> None:
        """Desconecta y deja de esperar."""
        self._parar_plazo()
        self._estado = _Estado.LIBRE
        if self.controlador is not None:
            self.controlador.desconectar()

    def _vaciar(self) -> None:
        self._encontrados.clear()
        self.lista.Clear()
        self._poner_controles()

    def _poner_controles(self) -> None:
        conectado = self._estado is _Estado.CONECTADO
        libre = self._estado in (_Estado.LIBRE, _Estado.BUSCANDO)
        self.buscar.Enable(self._clave in CONTROLADORES and libre)
        self.lista.Enable(bool(self._encontrados) and libre)
        self.conectar.Enable(conectado or (bool(self._encontrados) and libre))
        self.conectar.SetLabel(_("Desc&onectar") if conectado else _("C&onectar"))

    def _esperar(self, milisegundos: int, al_acabar: Callable[[], None]) -> None:
        self._parar_plazo()
        self._plazo = wx.CallLater(milisegundos, al_acabar)

    def _parar_plazo(self) -> None:
        if self._plazo is not None:
            self._plazo.Stop()

    def _buscar(self) -> None:
        if self.controlador is None:
            try:
                self.controlador = CONTROLADORES[self._clave](
                    partial(wx.CallAfter, self._recibir, self._clave))
            except ErrorPantalla as error:
                mostrar_error(self._padre, _("No se puede conectar"), error)
                return
        self._estado = _Estado.BUSCANDO
        self._vaciar()
        self._avisar(_("Buscando aparatos…"))
        self.controlador.buscar()
        self._esperar(_BUSQUEDA_MS, self._acabar_busqueda)

    def _acabar_busqueda(self) -> None:
        self._estado = _Estado.LIBRE
        self.controlador.parar_busqueda()
        if not self._encontrados:
            self._avisar(_(
                "No se ha encontrado ningún aparato. Compruebe que está encendido y con el cable en "
                "el USB-C izquierdo, o con el Bluetooth del ordenador activado. Si lo usa NVDA u "
                "otro programa, desconéctelo allí antes."))

    def _alternar(self) -> None:
        if self._estado is _Estado.CONECTADO:
            self.cerrar()
            self._poner_controles()
            self._avisar(_("Desconectado."))
            return
        aparato = self._encontrados[self.lista.GetSelection()]
        self._estado = _Estado.CONECTANDO
        self._avisar(_("Conectando con {aparato}…").format(aparato=aparato.nombre))
        self.lista.SetFocus()  # los botones van a quedar desactivados
        self._poner_controles()
        self.controlador.conectar(aparato)
        self._esperar(_CONEXION_MS, self._fallar)

    def _fallar(self) -> None:
        self.cerrar()
        self._poner_controles()
        self._avisar(_(
            "No se ha podido conectar. Apague y encienda el aparato, compruebe que no lo usa otro "
            "programa, como NVDA, y vuelva a buscarlo."))

    def _recibir(self, clave: str, aviso: Aparato | Suceso | Boton) -> None:
        """Ya en el hilo de la interfaz, donde la ventana puede haberse cerrado."""
        if not self._padre or clave != self._clave:
            return
        if isinstance(aviso, Boton):
            self._al_pulsar(aviso)
        elif isinstance(aviso, Aparato):
            self._anadir(aviso)
        elif aviso is Suceso.CONECTADO:
            if self._estado is _Estado.CONECTANDO:
                self._parar_plazo()
                self._estado = _Estado.CONECTADO
                self._poner_controles()
                self._avisar(_("Conectado."))
                self._al_conectar()
            elif self._estado is not _Estado.CONECTADO:  # llega tarde, tras haber desistido
                self.controlador.desconectar()
        elif self._estado is _Estado.CONECTANDO:
            self._fallar()
        elif self._estado is _Estado.CONECTADO:
            self.cerrar()
            self._poner_controles()
            self._avisar(_("Se ha perdido la conexión con el aparato."))

    def _anadir(self, aparato: Aparato) -> None:
        if self._estado is not _Estado.BUSCANDO or aparato in self._encontrados:
            return
        self._encontrados.append(aparato)
        texto = _("{aparato}, por {conexion}").format(
            aparato=aparato.nombre, conexion=_(aparato.conexion.value))
        self.lista.Append(texto)
        if len(self._encontrados) == 1:
            self.lista.SetSelection(0)
        self._poner_controles()
        self._avisar(_("Encontrado: {aparato}.").format(aparato=texto))
