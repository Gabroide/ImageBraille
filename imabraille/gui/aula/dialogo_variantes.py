"""Diálogo de las variantes: datos con su rango, campos del proyecto donde van y restricciones."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import wx

from imabraille.gui.aula.controles import Lista, agregar, boton, botones_aceptar
from imabraille.gui.dialogos_archivo import mostrar_error
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, interfaz, traducir
from imabraille.nucleo.fichas.filas import campos_de, fila_dato
from imabraille.nucleo.fichas.modelo import ErrorFicha
from imabraille.nucleo.fichas.variantes import (
    CampoVariable, EstadoVariable, ParametroVariable, Restriccion, TipoRestriccion, Variantes,
    azar_de, generar,
)
from imabraille.nucleo.funciones.estado import EstadoGrafica

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class DialogoDato(wx.Dialog):
    """Un dato: su nombre y su rango o sus valores. Al aceptar, `dato` y `distinto`."""

    def __init__(
        self, padre: wx.Window, dato: ParametroVariable | None, distinto: bool,
        ocupados: Sequence[str],
    ) -> None:
        super().__init__(padre, title=_("Dato que cambia"))
        self._ocupados, self.dato, self.distinto = ocupados, dato, distinto
        caja = wx.BoxSizer(wx.VERTICAL)
        libre = next((x for x in "abcdefghijklmnopqrstuvwxyz" if x not in ocupados), "")
        self._campos = [
            agregar(self, caja, etiqueta, wx.TextCtrl, value=valor, size=(360, -1))
            for etiqueta, valor in (
                (_("&Nombre, por ejemplo a:"), dato.nombre if dato else libre),
                (_("&Desde:"), dato.desde if dato else "1"),
                (_("&Hasta:"), dato.hasta if dato else "9"),
                (_("&Paso, de un valor al siguiente:"), dato.paso if dato else "1"),
                (_("O solo estos &valores, separados por punto y coma:"),
                 "; ".join(dato.lista) if dato else ""))]
        self.cero = wx.CheckBox(self, label=_("Que no pueda ser &0"))
        self.cero.SetValue(distinto)
        caja.Add(self.cero, 0, wx.ALL, 8)
        botones_aceptar(self, caja, self._aceptar)
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self._campos[0].SetFocus()

    def _aceptar(self) -> None:
        nombre, desde, hasta, paso, lista = (c.GetValue().strip() for c in self._campos)
        try:
            if nombre in self._ocupados:
                raise ErrorFicha(_("Ya hay un dato que se llama «{nombre}».").format(nombre=nombre))
            valores = tuple(v.strip() for v in lista.split(";") if v.strip())
            self.dato = ParametroVariable(nombre, desde, hasta, paso, valores)
        except ValueError as error:
            mostrar_error(self, _("El dato no es válido"), error)
            return
        self.distinto = self.cero.GetValue()
        self.EndModal(wx.ID_OK)


class DialogoVariantes(wx.Dialog):
    """Al aceptar, `variantes` son las escritas, o None si no hay ningún dato."""

    def __init__(
        self, padre: wx.Window, principal: "Ventana", estado: EstadoVariable,
        variantes: Variantes | None, semilla: int,
    ) -> None:
        super().__init__(
            padre, title=_("Variantes"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._principal, self._estado, self._semilla = principal, estado, semilla
        self.variantes = variantes
        restricciones = variantes.restricciones if variantes else ()
        self._datos = list(variantes.datos) if variantes else []
        self._distintos = {
            r.dato for r in restricciones if r.tipo is TipoRestriccion.NO_CERO}
        self._proyecto = campos_de(estado, interfaz())
        campos = variantes.campos if variantes else ()
        self._textos = [
            next((c.texto for c in campos if suyo.es(c)), None) for suyo in self._proyecto]
        caja = wx.BoxSizer(wx.VERTICAL)
        self.datos = Lista(
            self, caja, _("Da&tos que cambian:"), 100, self._editar_dato, self._eliminar_dato)
        botones = wx.WrapSizer(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        boton(self, botones, _("Aña&dir…"), lambda: self._pedir_dato(None))
        boton(self, botones, _("Ed&itar…"), self._editar_dato)
        boton(self, botones, _("E&liminar"), self._eliminar_dato)
        caja.Add(botones, 0, wx.EXPAND)
        self.campos = Lista(
            self, caja, _("&Campos del proyecto:"), 150, self._editar_campo, self._quitar_campo)
        boton(self, caja, _("Ca&mbiar el campo…"), self._editar_campo)
        self._casillas: dict[TipoRestriccion, wx.CheckBox] = {}
        for tipo, texto in (
            (TipoRestriccion.DISCRIMINANTE, _("Con di&scriminante mayor que 0")),
            (TipoRestriccion.RAICES_ENTERAS, _("Con &raíces enteras")),
        ):
            if isinstance(estado, EstadoGrafica):
                casilla = self._casillas[tipo] = wx.CheckBox(self, label=texto)
                casilla.SetValue(any(r.tipo is tipo for r in restricciones))
                caja.Add(casilla, 0, wx.LEFT | wx.TOP, 8)
        boton(self, caja, _("&Probar"), self._probar)
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        botones_aceptar(self, caja, self._aceptar)
        self.SetSizer(caja)
        self._poner_datos()
        self._poner_campos()
        principal.apariencia.preparar(self)
        self.CentreOnParent()
        self.datos.control.SetFocus()

    def _avisar(self, texto: str) -> None:
        self.aviso.avisar("")
        self.aviso.avisar(texto)
        self.Layout()

    # Datos.
    def _poner_datos(self, elegido: int | None = None) -> None:
        self.datos.poner(
            [traducir(fila_dato(d, d.nombre in self._distintos)) for d in self._datos], elegido)

    def _pedir_dato(self, indice: int | None) -> None:
        antes = None if indice is None else self._datos[indice]
        nombre = "" if antes is None else antes.nombre
        ocupados = [d.nombre for d in self._datos if d is not antes]
        with DialogoDato(self, antes, nombre in self._distintos, ocupados) as dialogo:
            self._principal.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return
            dato, distinto = dialogo.dato, dialogo.distinto
        self._distintos -= {nombre, dato.nombre}
        if distinto:
            self._distintos.add(dato.nombre)
        if indice is None:
            indice = len(self._datos)
            self._datos.append(dato)
        else:
            self._datos[indice] = dato
        self._poner_datos(indice)
        self.datos.control.SetFocus()
        self._avisar(
            _("Escriba {dato} en los campos del proyecto, en el enunciado o en la solución.").format(
                dato=f"{{{dato.nombre}}}"))

    def _editar_dato(self) -> None:
        if self.datos.elegido is None:
            self._avisar(_("No hay ningún dato. Use Añadir."))
        else:
            self._pedir_dato(self.datos.elegido)

    def _eliminar_dato(self) -> None:
        if self.datos.elegido is None:
            self._avisar(_("No hay ningún dato. Use Añadir."))
            return
        dato = self._datos.pop(self.datos.elegido)
        self._distintos.discard(dato.nombre)
        self._poner_datos()
        self.datos.control.SetFocus()
        self._avisar(_("Eliminado el dato {nombre}.").format(nombre=dato.nombre))

    # Campos.
    def _poner_campos(self) -> None:
        self.campos.poner([
            traducir(campo.fila(texto)) for campo, texto in zip(self._proyecto, self._textos)])

    def _editar_campo(self) -> None:
        """Pide el texto del campo; si es el del proyecto, no cambia."""
        indice = self.campos.elegido
        if indice is None:
            return
        campo, texto = self._proyecto[indice], self._textos[indice]
        estilo = wx.OK | wx.CANCEL | (wx.TE_MULTILINE if "\n" in campo.valor else 0)
        with wx.TextEntryDialog(
            self, _("{campo}. Escriba los datos entre llaves, por ejemplo {ejemplo}:").format(
                campo=campo.nombre, ejemplo="{a}"),
            _("Campo del proyecto"), campo.valor if texto is None else texto, estilo,
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            nuevo = dialogo.GetValue().strip()
        self._textos[indice] = None if nuevo == campo.valor.strip() else nuevo
        self._poner_campos()
        self.campos.control.SetFocus()

    def _quitar_campo(self) -> None:
        """Vuelve al valor del proyecto."""
        if self.campos.elegido is not None:
            self._textos[self.campos.elegido] = None
            self._poner_campos()
            self._avisar(_("El campo ya no cambia."))

    # Resultado.
    def leer(self) -> Variantes | None:
        """Las escritas, comprobadas con el proyecto. Lanza `ErrorFicha`."""
        campos: list[CampoVariable] = [
            campo.variable(texto) for campo, texto in zip(self._proyecto, self._textos)
            if texto is not None]
        if not self._datos and not campos:
            return None
        restricciones = [
            Restriccion(TipoRestriccion.NO_CERO, d.nombre) for d in self._datos
            if d.nombre in self._distintos]
        restricciones += [Restriccion(t) for t, c in self._casillas.items() if c.GetValue()]
        return Variantes(tuple(self._datos), tuple(campos), tuple(restricciones))

    def _generar(self) -> str | None:
        """Prueba una variante y dice sus datos. None, tras avisar, si no se puede."""
        try:
            with wx.BusyCursor():
                self.variantes = self.leer()
                if self.variantes is None:
                    return _("No hay variantes: todas las fichas serán iguales.")
                variante = generar(self.variantes, self._estado, azar_de(self._semilla, None))
        except ValueError as error:
            mostrar_error(self, _("Las variantes no son válidas"), error)
            return None
        return _("Por ejemplo: {datos}.").format(datos="; ".join(
            f"{nombre} = {valor}" for nombre, valor in variante.valores.items()))

    def _probar(self) -> None:
        ejemplo = self._generar()
        if ejemplo is not None:
            self._avisar(ejemplo)

    def _aceptar(self) -> None:
        if self._generar() is not None:
            self.EndModal(wx.ID_OK)
