"""Los tres pasos del asistente de gráficos estadísticos: datos, opciones y resumen."""

from collections.abc import Callable

import wx

from imabraille.gui.arbol_secciones import ETIQUETA, ArbolSecciones
from imabraille.gui.estadistica.recorrido_estadistica import RecorridoEstadistica
from imabraille.gui.graficas.controles import Campo, PanelPaso
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.estadistica.entrada import TEXTO, DatosEscritos, PrimeraLinea
from imabraille.nucleo.estadistica.estado import INTERVALOS, DatosGrafico, ModoIntervalos
from imabraille.nucleo.estadistica.graficos import TipoGrafico
from imabraille.nucleo.estadistica.informe import redactar_grafico
from imabraille.nucleo.funciones.definicion import ErrorDatos
from imabraille.nucleo.funciones.informe import Seccion

_ETIQUETAS_INTERVALOS = {
    ModoIntervalos.NUMERO: _("&Número de intervalos:"),
    ModoIntervalos.ANCHO: _("A&ncho de cada intervalo:"),
}


class PanelDatos(PanelPaso):
    """Área de texto con los datos. `importar` los pide de un archivo; None si se cancela."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoEstadistica,
        importar: Callable[[], DatosEscritos | None], avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido)
        self._importar, self._avisar = importar, avisar
        self._leidos: DatosEscritos | None = None  # los del último resumen anunciado
        self.datos = Campo(
            self, _("&Datos, uno por línea: «categoría; valor», con 3 valores como máximo:"),
            self._guardar, self._error, style=wx.TE_MULTILINE, size=(560, 240))
        self.primera = self.agregar(
            _("&Primera línea:"), wx.Choice, choices=[_(p.value) for p in PrimeraLinea])
        self.boton = wx.Button(self, label=_("&Importar CSV o XLSX…"))
        self.caja.Add(self.boton, 0, wx.ALL, 8)
        self.datos.texto.Bind(wx.EVT_KILL_FOCUS, self._al_salir)
        self.primera.Bind(wx.EVT_CHOICE, self._cambiar_primera)
        self.boton.Bind(wx.EVT_BUTTON, lambda _e: self.importar())

    def entrar(self) -> wx.Window:
        self._poner()
        return self.datos.texto

    def campos_con_clave(self) -> dict[str, Campo]:
        return {TEXTO: self.datos}

    def importar(self) -> None:
        """Sustituye los datos por los del archivo y anuncia lo leído o su error."""
        nuevos = self._importar()
        if nuevos is None:
            return
        self.recorrido.escritos = nuevos
        self._poner()
        self.datos.texto.SetFocus()
        self.datos.mostrar_error(self._error())
        self._anunciar()

    def _poner(self) -> None:
        escritos = self.recorrido.escritos
        self.datos.poner(escritos.texto)
        self.primera.SetSelection(list(PrimeraLinea).index(escritos.primera))

    def _guardar(self) -> None:
        self.recorrido.escritos = DatosEscritos(
            self.datos.texto.GetValue(), list(PrimeraLinea)[self.primera.GetSelection()])

    def _cambiar_primera(self, _evento: wx.CommandEvent) -> None:
        self._guardar()
        if self.recorrido.empezado:
            self.datos.mostrar_error(self._error())
            self._anunciar()

    def _al_salir(self, evento: wx.FocusEvent) -> None:
        evento.Skip()  # `Campo` anuncia el error, si lo hay
        wx.CallAfter(self._anunciar_al_salir)

    def _anunciar_al_salir(self) -> None:
        # Si el asistente se ha cerrado, el control destruido por wx vale False.
        texto = self.datos.texto
        if texto and texto.IsShownOnScreen() and not texto.HasFocus():
            self._anunciar()

    def _anunciar(self) -> None:
        """Dice cuántos datos se han leído, una vez por cambio; nada, si no se pueden leer."""
        if self.recorrido.escritos == self._leidos:
            return
        self._leidos = self.recorrido.escritos
        error = self._error()
        self._avisar("" if error else f"{traducir(self.recorrido.resumen_leido())}.")

    def _error(self) -> str:
        if not self.recorrido.empezado:
            return "" if self._leidos is None else _("No hay datos.")
        try:
            self.recorrido.escritos.leer()
        except ErrorDatos as error:
            return error.errores[TEXTO]
        return ""


class PanelGrafico(PanelPaso):
    """Tipo de gráfico, con sus opciones, y qué lleva la página de texto."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoEstadistica, avisar: Callable[[str], None]
    ) -> None:
        super().__init__(padre, recorrido)
        self._avisar = avisar
        self._grupos: list[tuple[int, ...]] = []  # los de la lista de series
        self.tipo = self.agregar(
            _("Tipo de &gráfico:"), wx.Choice, choices=[_(t.value) for t in TipoGrafico])
        self.series = self.agregar(_("Series que se di&bujan:"), wx.Choice)
        self._etiqueta_series = self.series.GetPrevSibling()
        self.modo = self.agregar(
            _("&Intervalos:"), wx.Choice, choices=[_(m.value) for m in ModoIntervalos])
        self._etiqueta_modo = self.modo.GetPrevSibling()
        self.intervalos = Campo(
            self, _ETIQUETAS_INTERVALOS[ModoIntervalos.NUMERO], self._guardar, self._error)
        self.otros = self.casilla(_("Reunir los sectores pequeños en «&Otros»"))
        self.con_tabla = self.casilla(_("Incluir la tabla de &datos en la página de texto"))
        self.tabla = self.agregar(
            _("Tabla braille e idioma del te&xto:"), wx.Choice, choices=[_(t.nombre) for t in Tabla])
        for control in (self.tipo, self.modo):
            control.Bind(wx.EVT_CHOICE, self._cambiar)
        for control in (self.series, self.tabla):
            control.Bind(wx.EVT_CHOICE, lambda _e: self._guardar())
        for control in (self.otros, self.con_tabla):
            control.Bind(wx.EVT_CHECKBOX, lambda _e: self._guardar())

    def entrar(self) -> wx.Window:
        r, grafico = self.recorrido, self.recorrido.grafico
        self.tipo.SetSelection(list(TipoGrafico).index(grafico.tipo))
        self.modo.SetSelection(list(ModoIntervalos).index(grafico.modo_intervalos))
        self.intervalos.poner(grafico.intervalos)
        self.otros.SetValue(grafico.agrupar_otros)
        self.con_tabla.SetValue(r.con_tabla)
        self.tabla.SetSelection(list(Tabla).index(r.tabla))
        self._mostrar_opciones()
        self._avisar(f"{traducir(r.resumen_leido())}.")
        return self.tipo

    def campos_con_clave(self) -> dict[str, Campo]:
        return {INTERVALOS: self.intervalos}

    def _guardar(self) -> None:
        r = self.recorrido
        posibles, lugar = r.series_posibles(), self.series.GetSelection()
        # Si el tipo acaba de cambiar, la lista todavía es la del anterior.
        elegidas = self._grupos[lugar] if posibles and lugar != wx.NOT_FOUND else ()
        r.con_tabla = self.con_tabla.GetValue()
        r.tabla = list(Tabla)[self.tabla.GetSelection()]
        r.elegir(DatosGrafico(
            list(TipoGrafico)[self.tipo.GetSelection()], elegidas,
            list(ModoIntervalos)[self.modo.GetSelection()], self.intervalos.texto.GetValue(),
            self.otros.GetValue()))

    def _cambiar(self, _evento: wx.CommandEvent) -> None:
        self._guardar()
        self.intervalos.mostrar_error("")
        self._mostrar_opciones()

    def _mostrar_opciones(self) -> None:
        """Deja a la vista solo las opciones del tipo elegido."""
        r, grafico = self.recorrido, self.recorrido.grafico
        self._grupos = r.series_posibles()
        self.series.Set([r.nombre_series(g) for g in self._grupos])
        if self._grupos:
            self.series.SetSelection(self._grupos.index(grafico.series))
        histograma = grafico.tipo is TipoGrafico.HISTOGRAMA
        for control, visible in (
            (self.series, bool(self._grupos)), (self._etiqueta_series, bool(self._grupos)),
            (self.modo, histograma), (self._etiqueta_modo, histograma),
            (self.otros, grafico.tipo is TipoGrafico.SECTORES),
        ):
            control.Show(visible)
        etiqueta = _ETIQUETAS_INTERVALOS.get(grafico.modo_intervalos)
        if etiqueta:
            self.intervalos.poner(grafico.intervalos, etiqueta)
        self.intervalos.mostrar(histograma and etiqueta is not None)
        self.recolocar()

    def _error(self) -> str:
        try:
            self.recorrido.grafico.leer_opciones()
        except ErrorDatos as error:
            return error.errores[INTERVALOS]
        return ""


class PanelResumen(PanelPaso):
    """El resumen y los avisos del gráfico dibujado, como irán en la página de texto."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoEstadistica, avisar: Callable[[str], None]
    ) -> None:
        super().__init__(padre, recorrido)
        self.arbol = self.agregar(
            _("Resumen {teclas}:").format(teclas=ETIQUETA), ArbolSecciones, 1,
            avisar=avisar, todo=_("todo el resumen"))

    def entrar(self) -> wx.Window:
        terminado = self.recorrido.terminado
        estado, dibujo = terminado.estado, terminado.dibujo
        secciones = redactar_grafico(dibujo, contenido_de(estado.tabla), estado.con_tabla)
        if dibujo.avisos:
            avisos = tuple(map(traducir, dibujo.avisos))
            secciones = (Seccion(_("Avisos"), avisos), *secciones)
        self.arbol.poner([(seccion, ()) for seccion in secciones])
        return self.arbol
