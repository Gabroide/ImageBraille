"""Último paso del asistente: parte del plano que se dibuja, marcas y opciones de la gráfica."""

import wx

from imabraille.gui.graficas.controles import Campo, PanelPaso
from imabraille.nucleo.funciones.definicion import (
    GENERAL,
    NOMBRES_VENTANA,
    DatosVentana,
    ErrorDatos,
)
from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.i18n import _, traducir, unir
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.funciones.estado import EstadoGrafica, GraficaTerminada, terminar
from imabraille.nucleo.funciones.estudio_grafica import EstudioGrafica
from imabraille.nucleo.funciones.grafica import OpcionesGrafica
from imabraille.nucleo.funciones.ventana import ErrorVentana
from imabraille.nucleo.pagina import Pagina


class PanelVentana(PanelPaso):
    """Propone una ventana para cada estudio nuevo; si no cambia, conserva lo escrito."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, pagina: Pagina, tabla: Tabla
    ) -> None:
        super().__init__(padre, recorrido)
        self._pagina = pagina
        self._propuesta_para: EstudioGrafica | None = None
        self.campos = {
            nombre: Campo(
                self, (_("{campo} (vacío, automático):") if nombre.startswith("paso")
                       else "{campo}:").format(campo=traducir(etiqueta)),
                lambda: None, lambda n=nombre: self._error(n))
            for nombre, etiqueta in NOMBRES_VENTANA.items()
        }
        self.misma_escala = self.casilla(_("&Misma escala en los dos ejes"))
        self.puntos = self.casilla(_("Señalar los &puntos notables"))
        self.cuadricula = self.casilla(_("Dibujar la &cuadrícula"))
        self.asintotas = self.casilla(_("&Dibujar las asíntotas"))
        self.tabla = self.agregar(
            _("Tabla &braille e idioma del texto:"), wx.Choice, choices=[_(t.nombre) for t in Tabla])
        self.tabla.SetSelection(list(Tabla).index(tabla))
        self.propuesta = wx.Button(self, label=_("&Volver a la propuesta automática"))
        self.caja.Add(self.propuesta, 0, wx.ALL, 8)
        self.propuesta.Bind(wx.EVT_BUTTON, self._volver_a_la_propuesta)

    def entrar(self) -> wx.Window:
        if self._propuesta_para is not self.recorrido.estudio():
            self._proponer()
        return self.campos["x_min"].texto

    def campos_con_clave(self) -> dict[str, Campo]:
        return self.campos

    def _proponer(self) -> None:
        estudio = self.recorrido.estudio()
        for nombre, texto in vars(DatosVentana.desde(estudio.ventana)).items():
            self.campos[nombre].poner(texto)
        opciones = OpcionesGrafica()
        self.misma_escala.SetValue(opciones.misma_escala)
        self.puntos.SetValue(opciones.puntos_notables)
        self.cuadricula.SetValue(opciones.cuadricula)
        self.asintotas.SetValue(opciones.asintotas)
        self._propuesta_para = estudio

    def _volver_a_la_propuesta(self, _evento: wx.CommandEvent) -> None:
        self._proponer()
        self.campos["x_min"].texto.SetFocus()

    def _datos(self) -> DatosVentana:
        return DatosVentana(**{n: campo.texto.GetValue() for n, campo in self.campos.items()})

    def _error(self, nombre: str) -> str:
        try:
            self._datos().construir(self._pagina)
        except ErrorDatos as error:
            return error.errores.get(nombre, "")
        except ErrorVentana:  # depende de varios campos: se dice al terminar
            pass
        return ""

    def terminar(self) -> GraficaTerminada:
        """Dibuja la gráfica. Lanza `ErrorDatos`."""
        opciones = OpcionesGrafica(
            puntos_notables=self.puntos.GetValue(), cuadricula=self.cuadricula.GetValue(),
            asintotas=self.asintotas.GetValue(), misma_escala=self.misma_escala.GetValue())
        try:
            estado = EstadoGrafica(
                tuple(self.recorrido.funciones), tuple(self.recorrido.regiones.lista),
                self._pagina, self._datos(), opciones, list(Tabla)[self.tabla.GetSelection()])
            return terminar(estado, self.recorrido.estudio().estudios)
        except ErrorVentana as error:
            raise ErrorDatos({GENERAL: unir((error, "."), "")}) from error
