"""Pasos 1 a 3 del asistente: tipo de función, parámetros y tramos."""

from collections.abc import Callable
from dataclasses import replace

import wx

from imabraille.gui.graficas.controles import Campo, PanelLista, PanelPaso
from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.i18n import _, interfaz, traducir
from imabraille.nucleo.funciones.definicion import (
    INFERIOR,
    INFINITOS,
    SUPERIOR,
    DatosLimite,
    DatosTramo,
    ErrorDatos,
)
from imabraille.nucleo.funciones.formula import tramo_escrito
from imabraille.nucleo.funciones.modelo import Tramo
from imabraille.nucleo.funciones.tipos import TIPOS

_MAX_CAMPOS = max(sum(not p.opciones for p in t.parametros) for t in TIPOS.values())
_LIMITES = {  # etiqueta del campo y de sus dos casillas
    INFERIOR: (_("Límite inferior:"), _("El límite inferior está incluido"),
               _("El límite inferior es {infinito}")),
    SUPERIOR: (_("Límite superior:"), _("El límite superior está incluido"),
               _("El límite superior es {infinito}")),
}


class PanelTipo(PanelPaso):
    """Paso 1. `al_cambiar` avisa de que el título y los botones pueden cambiar."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, al_cambiar: Callable[[], None]
    ) -> None:
        super().__init__(padre, recorrido)
        self._al_cambiar = al_cambiar
        self.definicion = self.agregar(
            _("&Definición:"), wx.Choice, choices=[_("una función"), _("función a trozos")])
        self.tipo = self.agregar(
            _("Tipo de &función:"), wx.Choice, choices=[traducir(t.nombre) for t in TIPOS.values()])
        self.definicion.Bind(wx.EVT_CHOICE, self._cambio)
        self.tipo.Bind(wx.EVT_CHOICE, self._cambio)

    def entrar(self) -> wx.Window:
        self.definicion.SetSelection(int(self.recorrido.a_trozos))
        self.tipo.SetSelection(list(TIPOS).index(self.recorrido.actual.tipo))
        # En los tramos siguientes ya se sabe que es a trozos.
        return self.tipo if self.recorrido.tramos else self.definicion

    def _cambio(self, _evento: wx.CommandEvent) -> None:
        recorrido = self.recorrido
        recorrido.a_trozos = self.definicion.GetSelection() == 1
        recorrido.actual = recorrido.actual.con_tipo(list(TIPOS)[self.tipo.GetSelection()])
        self._al_cambiar()


class _ControlLimite:
    """Un límite del tramo: infinito o número, incluido o excluido."""

    def __init__(self, panel: "PanelParametros", clave: str) -> None:
        self._panel, self._clave = panel, clave
        etiqueta, incluido, self._texto_infinito = _LIMITES[clave]
        self.infinito = panel.casilla("")
        self.reescribir()
        self.campo = Campo(panel, etiqueta, self._cambio, lambda: panel.error(clave))
        self.incluido = panel.casilla(incluido)
        self.infinito.Bind(wx.EVT_CHECKBOX, lambda _e: self._cambio())
        self.incluido.Bind(wx.EVT_CHECKBOX, lambda _e: self._cambio())

    def reescribir(self) -> None:
        """Infinito con palabras o con su signo."""
        infinito = INFINITOS[self._panel.recorrido.formulas][self._clave]
        self.infinito.SetLabel(self._texto_infinito.format(infinito=_(infinito)))

    def poner(self, datos: DatosLimite, visible: bool) -> None:
        self.infinito.SetValue(datos.infinito)
        self.campo.poner(datos.texto)
        self.incluido.SetValue(datos.incluido)
        self._activar()
        self.infinito.Show(visible)
        self.campo.mostrar(visible)
        self.incluido.Show(visible)

    def _activar(self) -> None:
        finito = not self.infinito.GetValue()
        self.campo.texto.Enable(finito)
        self.incluido.Enable(finito)

    def _cambio(self) -> None:
        self._activar()
        datos = DatosLimite(
            self.infinito.GetValue(), self.campo.texto.GetValue(), self.incluido.GetValue())
        self._panel.cambiar(replace(self._panel.recorrido.actual, **{self._clave: datos}))
        if datos.infinito:
            self.campo.mostrar_error("")


class PanelParametros(PanelPaso):
    """Paso 2. Los campos se reutilizan: con el tipo de función solo cambian sus etiquetas."""

    def __init__(self, padre: wx.Window, recorrido: Recorrido) -> None:
        super().__init__(padre, recorrido)
        self._forma = wx.StaticText(self)
        self.caja.Add(self._forma, 0, wx.ALL, 8)
        self._nombres: list[str] = []  # parámetro de cada campo visible
        self._nombre_opcion = ""
        self._opciones: tuple[str, ...] = ()
        self.opcion = self.agregar(_("Función:"), wx.Choice)
        self._etiqueta_opcion = self.opcion.GetPrevSibling()
        self.opcion.Bind(wx.EVT_CHOICE, self._al_elegir)
        self.campos = [self._crear_campo(i) for i in range(_MAX_CAMPOS)]
        self.limites = {clave: _ControlLimite(self, clave) for clave in (INFERIOR, SUPERIOR)}
        self.formula = self.agregar(
            _("Fórmula resultante:"), wx.TextCtrl, size=(460, 70),
            style=wx.TE_MULTILINE | wx.TE_READONLY)

    def _crear_campo(self, i: int) -> Campo:
        return Campo(
            self, "", lambda: self.cambiar(self.recorrido.actual.con_parametro(
                self._nombres[i], self.campos[i].texto.GetValue())),
            lambda: self.error(self._nombres[i]) if i < len(self._nombres) else "")

    def entrar(self) -> wx.Window:
        actual = self.recorrido.actual
        tipo = TIPOS[actual.tipo]
        self._forma.SetLabelText(_("Forma general: {forma}").format(forma=traducir(tipo.forma)))
        opcion = next((p for p in tipo.parametros if p.opciones), None)
        self._etiqueta_opcion.Show(opcion is not None)
        self.opcion.Show(opcion is not None)
        if opcion is not None:
            self._nombre_opcion, self._opciones = opcion.nombre, opcion.opciones
            self._etiqueta_opcion.SetLabel(f"{traducir(opcion.etiqueta)}:")
            self.opcion.Set([_(o) for o in opcion.opciones])
            self.opcion.SetSelection(opcion.opciones.index(actual.valor(opcion.nombre)))
        normales = [p for p in tipo.parametros if not p.opciones]
        self._nombres = [p.nombre for p in normales]
        for campo in self.campos[len(normales):]:
            campo.poner("", "")
            campo.mostrar(False)
        for campo, parametro in zip(self.campos, normales):
            campo.poner(actual.valor(parametro.nombre), f"{traducir(parametro.etiqueta)}:")
            campo.mostrar(True)
        for clave, limite in self.limites.items():
            limite.poner(getattr(actual, clave), self.recorrido.a_trozos)
        self.reescribir()
        return self.campos[0].texto if opcion is None else self.opcion

    def campos_con_clave(self) -> dict[str, Campo]:
        limites = {clave: limite.campo for clave, limite in self.limites.items()}
        return dict(zip(self._nombres, self.campos)) | limites

    def reescribir(self) -> None:
        for limite in self.limites.values():
            limite.reescribir()
        self._poner_formula()

    def cambiar(self, datos: DatosTramo) -> None:
        """Guarda los datos y pone al día la fórmula."""
        self.recorrido.actual = datos
        self._poner_formula()

    def error(self, clave: str) -> str:
        """Error del campo con esa clave; vacío si no lo tiene."""
        try:
            self._tramo()
        except ErrorDatos as error:
            return error.errores.get(clave, "")
        return ""

    def _al_elegir(self, _evento: wx.CommandEvent) -> None:
        self.cambiar(self.recorrido.actual.con_parametro(
            self._nombre_opcion, self._opciones[self.opcion.GetSelection()]))

    def _tramo(self) -> Tramo:
        actual = self.recorrido.actual
        return actual.construir() if self.recorrido.a_trozos else Tramo(actual.expresion())

    def _poner_formula(self) -> None:
        try:
            texto = tramo_escrito(self._tramo(), self.recorrido.formulas, interfaz())
        except ErrorDatos as error:
            texto = _("Sin fórmula. {error}").format(error=traducir(error))
        self.formula.ChangeValue(texto)


class PanelTramos(PanelLista):
    """Paso 3. `ir` muestra el paso al que lleva un botón; `avisar` anuncia los cambios."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, ir: Callable[[], None],
        avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido, avisar, _("&Tramos:"), (
            (_("Añad&ir…"), self._anadir), (_("&Editar…"), self.editar), (_("E&liminar"), self._eliminar),
            (_("S&ubir"), lambda: self._mover(-1)), (_("&Bajar"), lambda: self._mover(1)),
        ), _("No hay ningún tramo. Use Añadir."))
        self._ir = ir

    def textos(self) -> list[str]:
        return self.recorrido.textos_tramos()

    def elegido(self) -> int | None:
        return self.recorrido.elegido

    def elegir(self, indice: int) -> None:
        self.recorrido.elegido = indice

    def _anadir(self) -> None:
        self.recorrido.anadir()
        self._ir()

    def editar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self.recorrido.editar(indice)
            self._ir()

    def _eliminar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self.recorrido.eliminar(indice)
            self.poner_lista()
            self.avisar(_("Tramo {n} eliminado. Quedan: {quedan}.").format(
                n=indice + 1, quedan=len(self.recorrido.tramos) or _("ninguno")))

    def _mover(self, sentido: int) -> None:
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        if self.recorrido.mover(indice, sentido):
            self.poner_lista()
            self.avisar(_("El tramo {antes} es ahora el {ahora}.").format(
                antes=indice + 1, ahora=indice + sentido + 1))
        else:
            aviso = (
                _("El tramo {n} ya es el primero.") if sentido < 0
                else _("El tramo {n} ya es el último."))
            self.avisar(aviso.format(n=indice + 1))
