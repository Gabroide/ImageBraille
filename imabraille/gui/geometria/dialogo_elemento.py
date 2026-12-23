"""Diálogo con los datos y las marcas de un elemento de la figura."""

from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.geometria.recorrido_figura import RecorridoFigura
from imabraille.gui.graficas.controles import Campo, PanelPaso
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos, Errores
from imabraille.nucleo.geometria.construccion import DosSoluciones
from imabraille.nucleo.geometria.definicion import DatosElemento
from imabraille.nucleo.geometria.exactos import ErrorGeometria
from imabraille.nucleo.geometria.formas import FORMAS, NO, SI, CampoForma, Clase
from imabraille.nucleo.geometria.lectura import leer_campo

if TYPE_CHECKING:
    from imabraille.gui.apariencia import GestorApariencia

_ELEMENTOS = list(dict.fromkeys(f.elemento for f in FORMAS.values()))
_SOLUCION = "solucion"  # se pregunta al aceptar, solo si hay dos
_AYUDAS = {
    Clase.PUNTO: _("(nombre de un punto, «2; 3» o «A = 2; 3»)"),
    Clase.PUNTOS: _("(uno por línea: nombre, «2; 3» o «A = 2; 3»)"),
    Clase.LADOS: _("(por ejemplo, «AB, CD» o «todos»)"),
    Clase.VERTICES: _("(por ejemplo, «A, C» o «todos»)"),
}


class PanelCampos(PanelPaso):
    """Un control por campo de la forma. Se crea de nuevo al cambiar de forma."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoFigura, datos: DatosElemento,
        indice: int | None, al_escribir: Callable[[], None],
    ) -> None:
        super().__init__(padre, recorrido)
        self._forma, self._al_escribir = datos.forma, al_escribir
        self._puntos = recorrido.puntos_antes(indice)
        self._campos: dict[str, Campo] = {}
        self._otros: dict[str, wx.CheckBox | wx.Choice] = {}
        self._opciones: dict[str, tuple[str, ...]] = {}  # de cada lista, sin traducir
        for campo in FORMAS[datos.forma].campos:
            if campo.clave != _SOLUCION:
                self._poner_campo(campo, datos.valor(campo.clave))

    def _poner_campo(self, campo: CampoForma, valor: str) -> None:
        if campo.clase is Clase.CASILLA:
            self._otros[campo.clave] = casilla = self.casilla(traducir(campo.etiqueta))
            casilla.SetValue(valor == SI)
            return
        etiqueta = f"{traducir(campo.etiqueta)} {_AYUDAS.get(campo.clase, '')}".rstrip() + ":"
        if campo.clase is Clase.OPCION:
            self._otros[campo.clave] = eleccion = self.agregar(
                etiqueta, wx.Choice, choices=[_(o) for o in campo.opciones])
            self._opciones[campo.clave] = campo.opciones
            eleccion.SetSelection(campo.opciones.index(valor))
            return
        opciones = {}
        if campo.clase is Clase.PUNTO:
            opciones = {"clase": wx.ComboBox, "choices": list(self._puntos)}
        elif campo.clase is Clase.PUNTOS:
            opciones = {"style": wx.TE_MULTILINE, "size": (-1, 120)}
        nuevo = Campo(
            self, etiqueta, self._al_escribir, lambda: self._error(campo), **opciones)
        nuevo.poner(valor)
        self._campos[campo.clave] = nuevo

    def campos_con_clave(self) -> dict[str, Campo]:
        return self._campos

    def datos(self) -> DatosElemento:
        """Lo escrito, sin comprobar."""
        valores = {clave: campo.texto.GetValue() for clave, campo in self._campos.items()}
        for clave, control in self._otros.items():
            if isinstance(control, wx.CheckBox):
                valores[clave] = SI if control.GetValue() else NO
            else:
                valores[clave] = self._opciones[clave][control.GetSelection()]
        return DatosElemento(self._forma, valores)

    def _error(self, campo: CampoForma) -> str:
        """El del campo solo; los que dependen de varios se dicen al aceptar."""
        try:
            leer_campo(campo, self._campos[campo.clave].texto.GetValue(), self._puntos)
        except ErrorGeometria as error:
            return f"{traducir(error)}."
        return ""


class DialogoElemento(wx.Dialog):
    """Guarda el elemento en `recorrido` al aceptar. `indice` es None si es nuevo."""

    def __init__(
        self, padre: wx.Window, gestor: "GestorApariencia", recorrido: RecorridoFigura,
        indice: int | None,
    ) -> None:
        super().__init__(
            padre, title=_("Añadir elemento") if indice is None else _("Editar elemento"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._gestor, self._recorrido, self._indice = gestor, recorrido, indice
        if indice is None:
            datos = recorrido.propuesta(next(iter(FORMAS)), None)
        else:
            datos = recorrido.elementos[indice]
        self._solucion = datos.campos.get(_SOLUCION, "")
        self._formas: list[str] = []  # las de la segunda lista
        self._cuerpo = desplazable.ScrolledPanel(self)
        caja = wx.BoxSizer(wx.VERTICAL)
        self._cuerpo.SetSizer(caja)
        self.elemento = self._lista(caja, _("&Elemento:"))
        self.elemento.Set([traducir(e) for e in _ELEMENTOS])
        self.definicion = self._lista(caja, _("&Definido por:"))
        self._poner_formas(datos.forma)
        self.oculto = wx.CheckBox(
            self._cuerpo, label=_("&Oculto en la versión del alumno de las fichas"))
        self.oculto.SetValue(datos.oculto)
        caja.Add(self.oculto, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        self.campos = PanelCampos(self._cuerpo, recorrido, datos, indice, self._al_escribir)
        caja.Add(self.campos, 1, wx.EXPAND)
        self._cuerpo.SetupScrolling()
        self._aviso = Aviso(self)
        botones = self.CreateButtonSizer(wx.OK | wx.CANCEL)
        self.FindWindow(wx.ID_OK).SetLabel(_("&Aceptar"))
        self.FindWindow(wx.ID_CANCEL).SetLabel(_("Cancelar"))
        disposicion = wx.BoxSizer(wx.VERTICAL)
        disposicion.Add(self._cuerpo, 1, wx.EXPAND)
        disposicion.Add(self._aviso, 0, wx.EXPAND | wx.ALL, 8)
        disposicion.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(disposicion)
        self.elemento.Bind(wx.EVT_CHOICE, self._cambiar_elemento)
        self.definicion.Bind(wx.EVT_CHOICE, lambda _e: self._cambiar_forma())
        self.Bind(wx.EVT_BUTTON, lambda _e: self.aceptar(), id=wx.ID_OK)
        gestor.preparar(self)
        self.elemento.SetFocus()
        self.CentreOnParent()

    def _lista(self, caja: wx.Sizer, etiqueta: str) -> wx.Choice:
        caja.Add(wx.StaticText(self._cuerpo, label=etiqueta), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        lista = wx.Choice(self._cuerpo)
        caja.Add(lista, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return lista

    def _poner_formas(self, forma: str) -> None:
        elemento = FORMAS[forma].elemento
        self._formas = [clave for clave, f in FORMAS.items() if f.elemento == elemento]
        self.elemento.SetSelection(_ELEMENTOS.index(elemento))
        self.definicion.Set([traducir(FORMAS[clave].definicion) for clave in self._formas])
        self.definicion.SetSelection(self._formas.index(forma))

    def _cambiar_elemento(self, _evento: wx.CommandEvent) -> None:
        elegido = _ELEMENTOS[self.elemento.GetSelection()]
        self._poner_formas(next(c for c, f in FORMAS.items() if f.elemento == elegido))
        self._cambiar_forma()

    def _cambiar_forma(self) -> None:
        """Campos de la forma elegida, con sus valores iniciales. El foco sigue en la lista."""
        self._solucion = ""
        datos = self._recorrido.propuesta(
            self._formas[self.definicion.GetSelection()], self._indice)
        anteriores = self.campos
        self.Freeze()
        try:
            self.campos = PanelCampos(
                self._cuerpo, self._recorrido, datos, self._indice, self._al_escribir)
            self._cuerpo.GetSizer().Replace(anteriores, self.campos)
            anteriores.Destroy()
            self._gestor.refrescar()
        finally:
            self.Thaw()
        self._avisar("")

    def _al_escribir(self) -> None:
        self._solucion = ""  # con otros datos, las soluciones son otras

    def aceptar(self) -> None:
        """Guarda y cierra o, si algo no es válido, lo dice y se queda."""
        datos = replace(self.campos.datos(), oculto=self.oculto.GetValue())
        if self._solucion:
            datos = replace(datos, campos={**datos.campos, _SOLUCION: self._solucion})
        try:
            self._recorrido.guardar(datos, self._indice)
        except DosSoluciones as error:
            if self._elegir_solucion(error):
                self.aceptar()
        except ErrorDatos as error:
            self._mostrar_errores(error.errores)
        else:
            self.EndModal(wx.ID_OK)

    def _elegir_solucion(self, error: DosSoluciones) -> bool:
        with wx.SingleChoiceDialog(
            self, traducir(error), _("Dos soluciones"), [traducir(o) for o in error.opciones]
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return False
            self._solucion = str(dialogo.GetSelection() + 1)
        return True

    def _mostrar_errores(self, errores: Errores) -> None:
        self.campos.mostrar_errores(errores)
        self._avisar(errores.get(GENERAL, ""))

    def _avisar(self, texto: str) -> None:
        self._aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self._aviso.avisar(texto)
        self._aviso.Wrap(self.GetClientSize().width - 16)
        self.Layout()
