"""Paso «Regiones» del asistente, opcional: la lista y los datos de cada región."""

from collections.abc import Callable

import wx

from imabraille.gui.graficas.controles import Campo, PanelLista, PanelPaso
from imabraille.gui.graficas.recorrido import Paso, Recorrido
from imabraille.i18n import _
from imabraille.nucleo.funciones.definicion import INFERIOR, SUPERIOR, ErrorDatos
from imabraille.nucleo.funciones.definicion_grafica import CON_LIMITES
from imabraille.nucleo.funciones.regiones import TipoRegion
from imabraille.nucleo.regiones.modelo import Trama

_TIPOS = {
    TipoRegion.ENTRE: _("entre dos funciones"),
    TipoRegion.BAJO: _("bajo una curva, hasta el eje x"),
    TipoRegion.ENCIMA: _("inecuación: y mayor que la función"),
    TipoRegion.DEBAJO: _("inecuación: y menor que la función"),
}
_LIMITES = {INFERIOR: _("Límite inferior de x"), SUPERIOR: _("Límite superior de x")}


class PanelRegiones(PanelLista):
    """`ir` muestra el paso al que lleva un botón; `avisar` anuncia los cambios."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, ir: Callable[[], None],
        avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido, avisar, _("Re&giones (puede no haber ninguna):"), (
            (_("Añad&ir…"), self._anadir), (_("&Editar…"), self.editar),
            (_("E&liminar"), self._eliminar),
        ), _("No hay ninguna región. Use Añadir."))
        self._ir = ir

    def textos(self) -> list[str]:
        return self.recorrido.regiones.textos()

    def elegido(self) -> int | None:
        return self.recorrido.regiones.elegida

    def elegir(self, indice: int) -> None:
        self.recorrido.regiones.elegida = indice

    def _anadir(self) -> None:
        self.recorrido.regiones.nueva()
        self._abrir()

    def editar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self.recorrido.regiones.editar(indice)
            self._abrir()

    def _abrir(self) -> None:
        self.recorrido.paso = Paso.REGION
        self._ir()

    def _eliminar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self.recorrido.regiones.eliminar(indice)
            self.poner_lista()
            self.avisar(_("Región {n} eliminada. Quedan: {quedan}.").format(
                n=indice + 1, quedan=len(self.recorrido.regiones.lista) or _("ninguna")))


class PanelRegion(PanelPaso):
    """Datos de una región. Con una sola función no se pregunta cuál."""

    def __init__(self, padre: wx.Window, recorrido: Recorrido) -> None:
        super().__init__(padre, recorrido)
        self._tipos: list[TipoRegion] = []
        self._otras: list[int] = []  # posición de cada función de la segunda lista
        self.tipo = self.agregar(_("&Tipo de región:"), wx.Choice)
        self.funcion = self.agregar(_("&Función:"), wx.Choice)
        self.otra = self.agregar(_("&Otra función:"), wx.Choice)
        self.campos = {
            clave: Campo(
                self, "", lambda c=clave: self._escribir(c), lambda c=clave: self._error(c))
            for clave in (INFERIOR, SUPERIOR)}
        self.trama = self.agregar(
            _("Tra&ma:"), wx.Choice, choices=[_(t.value).capitalize() for t in Trama])
        self.tipo.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar(
            tipo=self._tipos[self.tipo.GetSelection()]))
        self.funcion.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar(
            funcion=self.funcion.GetSelection()))
        self.otra.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar(
            otra=self._otras[self.otra.GetSelection()]))
        self.trama.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar(
            trama=list(Trama)[self.trama.GetSelection()]))

    def entrar(self) -> wx.Window:
        self._poner()
        return self.tipo

    def reescribir(self) -> None:
        self._poner()

    def campos_con_clave(self) -> dict[str, Campo]:
        return self.campos

    def _poner(self) -> None:
        """Pone los datos de la región actual y solo los controles que le hacen falta."""
        region, funciones = self.recorrido.regiones.actual, self.recorrido.textos_funciones()
        varias = len(funciones) > 1
        self._tipos = [t for t in _TIPOS if varias or t is not TipoRegion.ENTRE]
        self._llenar(self.tipo, [_TIPOS[t] for t in self._tipos], self._tipos.index(region.tipo))
        self._llenar(self.funcion, funciones, region.funcion, varias)
        self._otras = [i for i in range(len(funciones)) if i != region.funcion]
        self._llenar(
            self.otra, [funciones[i] for i in self._otras],
            0 if region.otra is None else self._otras.index(region.otra),
            region.otra is not None)
        etiqueta = (
            "{limite}:" if region.tipo in CON_LIMITES
            else _("{limite} (vacíos los dos, toda la ventana):"))
        for clave, campo in self.campos.items():
            campo.poner(getattr(region, clave), etiqueta.format(limite=_LIMITES[clave]))
        self.trama.SetSelection(list(Trama).index(region.trama))
        self.recolocar()

    def _llenar(
        self, control: wx.Choice, textos: list[str], elegido: int, visible: bool = True
    ) -> None:
        # Rehacer la lista que tiene el foco haría que NVDA la leyera entera otra vez.
        if control.GetStrings() != textos:
            control.Set(textos)
        if textos:
            control.SetSelection(elegido)
        control.GetPrevSibling().Show(visible)
        control.Show(visible)

    def _cambiar(self, **campos: TipoRegion | Trama | int) -> None:
        self.recorrido.regiones.cambiar(**campos)
        self._poner()

    def _escribir(self, clave: str) -> None:
        self.recorrido.regiones.cambiar(**{clave: self.campos[clave].texto.GetValue()})

    def _error(self, clave: str) -> str:
        try:
            self.recorrido.regiones.comprobar()
        except ErrorDatos as error:
            return error.errores.get(clave, "")
        return ""
