"""Paso «Funciones» del asistente: las que lleva la gráfica, con su estilo de línea."""

from collections.abc import Callable, Sequence
from dataclasses import replace

import wx

from imabraille.gui.graficas.controles import PanelLista
from imabraille.gui.graficas.recorrido import Recorrido
from imabraille.i18n import _
from imabraille.nucleo.funciones.definicion_grafica import DatosFuncion


def filas_funciones(textos: Sequence[str], funciones: Sequence[DatosFuncion]) -> list[str]:
    """Los textos de las funciones, que dicen cuáles no ve el alumno en una ficha."""
    return [
        _("{funcion}, oculta en la versión del alumno").format(funcion=texto) if datos.oculta
        else texto for texto, datos in zip(textos, funciones)]


class PanelFunciones(PanelLista):
    """`ir` muestra el paso al que lleva un botón; `avisar` anuncia los cambios."""

    def __init__(
        self, padre: wx.Window, recorrido: Recorrido, ir: Callable[[], None],
        avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido, avisar, _("&Funciones:"), (
            (_("Añad&ir…"), self._anadir), (_("&Editar…"), self.editar),
            (_("E&liminar"), self._eliminar), (_("Cam&biar estilo"), self._cambiar_estilo),
            (_("&Ocultar o mostrar al alumno"), self._ocultar),
        ), _("No hay ninguna función. Use Añadir."))
        self._ir = ir

    def textos(self) -> list[str]:
        return filas_funciones(self.recorrido.textos_funciones(), self.recorrido.funciones)

    def elegido(self) -> int | None:
        return self.recorrido.funcion_elegida

    def elegir(self, indice: int) -> None:
        self.recorrido.funcion_elegida = indice

    def _anadir(self) -> None:
        motivo = self.recorrido.anadir_funcion()
        if motivo:
            self.avisar(motivo)
        else:
            self._ir()

    def editar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self.recorrido.editar_funcion(indice)
            self._ir()

    def _eliminar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        nombre = self._nombres()[indice]
        regiones = self.recorrido.eliminar_funcion(indice)
        self.poner_lista()
        aviso = _("{nombre} eliminada. Quedan: {quedan}.").format(
            nombre=nombre, quedan=len(self.recorrido.funciones) or _("ninguna"))
        if self.recorrido.funciones:
            aviso += " " + _("Las letras se han repartido de nuevo.")
        if regiones:
            aviso += " " + _("Regiones eliminadas, porque la usaban: {n}.").format(n=regiones)
        self.avisar(aviso)

    def _cambiar_estilo(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        otra = self.recorrido.cambiar_estilo(indice)
        self.poner_lista()
        nombres = self._nombres()
        aviso = ". ".join(
            _("{nombre}: línea {estilo}").format(
                nombre=nombres[i], estilo=_(self.recorrido.funciones[i].estilo.value))
            for i in (indice, otra) if i is not None)
        self.avisar(f"{aviso}.")

    def _ocultar(self) -> None:
        """Cambia si la función falta en la versión del alumno de una ficha."""
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        funciones = self.recorrido.funciones
        funciones[indice] = replace(funciones[indice], oculta=not funciones[indice].oculta)
        self.poner_lista()
        self.avisar((
            _("{nombre}: en las fichas, solo sale en el solucionario.") if funciones[indice].oculta
            else _("{nombre}: en las fichas, sale en las dos versiones.")
        ).format(nombre=self._nombres()[indice]))

    def _nombres(self) -> list[str]:
        return [_("Función {clave}").format(clave=c.clave) for c in self.recorrido.grafica().curvas]
