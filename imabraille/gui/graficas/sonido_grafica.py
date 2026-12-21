"""Menú Sonido de una gráfica: barrido, tono de cada paso y exportación a WAV."""

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

import numpy as np
import wx

from imabraille.gui.dialogo_sonido import elegir_sonido
from imabraille.gui.dialogos_archivo import elegir_ruta, mostrar_error
from imabraille.gui.menus import Elemento
from imabraille.gui.sonido import SIN_AUDIO, reproductor
from imabraille.i18n import _
from imabraille.nucleo.funciones.estado import GraficaTerminada
from imabraille.nucleo.funciones.recorrido import RecorridoGrafica
from imabraille.nucleo.serializacion import escribir_seguro
from imabraille.nucleo.sonido.sintesis import barrido, preparar, tono_paso
from imabraille.nucleo.sonido.wav import a_wav

if TYPE_CHECKING:
    from imabraille.gui.apariencia import GestorApariencia
    from imabraille.gui.graficas.ventana_grafica import VentanaGrafica

_TIPOS_WAV = _("Sonido WAV (*.wav)|*.wav")


class SonidoGrafica:
    """La función activa es la de la exploración. Escape corta el barrido."""

    def __init__(
        self, ventana: "VentanaGrafica", terminada: GraficaTerminada, gestor: "GestorApariencia"
    ) -> None:
        self._ventana, self._gestor = ventana, gestor
        self._recorrido = ventana.exploracion.recorrido
        self._plano = terminada.grafica.escala.ventana
        self._curvas = preparar(terminada.grafica.modelo, terminada.estudios, self._plano)
        self._avisado = False
        ventana.exploracion.al_mover = self._paso
        # Antes que la exploración y el editor, que usan Escape para otra cosa.
        ventana.Bind(wx.EVT_CHAR_HOOK, self._tecla)

    def menu(self) -> list[Elemento]:
        """Elementos del menú Sonido."""
        return [
            (wx.ID_ANY, _("Barrido de la función &activa\tF9"), lambda _e: self.barrer(False)),
            (wx.ID_ANY, _("Barrido de &todas las funciones\tShift+F9"),
             lambda _e: self.barrer(True)),
            # Sin atajo en el menú: Escape también sale de la exploración.
            (wx.ID_ANY, _("&Parar (Escape)"), lambda _e: self.parar()),
            None,
            (wx.ID_ANY, _("&Exportar a WAV la función activa…"), lambda _e: self.exportar(False)),
            (wx.ID_ANY, _("E&xportar a WAV todas las funciones…"),
             lambda _e: self.exportar(True)),
            None,
            (wx.ID_ANY, _("&Opciones de sonido…"), lambda _e: self.elegir_opciones()),
        ]

    def barrer(self, todas: bool) -> None:
        """Reproduce el barrido. No se anuncia con voz, que taparía el principio."""
        self._ventana.SetStatusText(_("Barrido en marcha. Escape para parar."))
        reproductor.reproducir(self._crear(todas), self._sin_audio)

    def parar(self) -> None:
        """Corta el sonido."""
        reproductor.parar()
        self._ventana.SetStatusText(_("Sonido parado."))

    def exportar(self, todas: bool) -> None:
        """Guarda el barrido en un archivo."""
        ruta = elegir_ruta(
            self._ventana, _("Exportar el barrido"), _TIPOS_WAV, f"{self._ventana.nombre}.wav")
        if ruta is None:
            return
        try:
            with wx.BusyCursor():
                escribir_seguro(ruta, a_wav(self._crear(todas)()))
        except OSError as error:
            mostrar_error(self._ventana, _("No se pudo exportar"), error)
            return
        self._ventana.editor.voz.anunciar(_("Exportado a {archivo}.").format(archivo=ruta.name))

    def elegir_opciones(self) -> None:
        """Abre el diálogo. Lo elegido vale para todas las gráficas."""
        elegidas = elegir_sonido(self._ventana, self._gestor, reproductor.opciones)
        if elegidas is not None:
            reproductor.opciones = elegidas

    def _crear(self, todas: bool) -> Callable[[], np.ndarray]:
        activa = self._recorrido.activa
        curvas = self._curvas if todas else self._curvas[activa:activa + 1]
        return partial(barrido, curvas, self._plano, reproductor.opciones)

    def _paso(self, recorrido: RecorridoGrafica) -> None:
        if reproductor.opciones.pasos:
            crear = partial(
                tono_paso, recorrido.x, recorrido.valor, recorrido.activa, self._plano,
                reproductor.opciones)
            reproductor.reproducir(crear, self._sin_audio_en_paso)

    def _sin_audio(self) -> None:
        if self._ventana:  # puede haberse cerrado mientras tanto
            wx.MessageBox(SIN_AUDIO, _("Sin audio"), wx.OK | wx.ICON_WARNING, self._ventana)

    def _sin_audio_en_paso(self) -> None:
        """Avisa solo una vez: si no, no dejaría explorar."""
        if not self._avisado:
            self._avisado = True
            self._sin_audio()

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() == wx.WXK_ESCAPE and reproductor.sonando:
            self.parar()
        else:
            evento.Skip()
