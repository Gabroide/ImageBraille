"""Los tres pasos del asistente de figuras: plano, elementos y propiedades."""

from collections.abc import Callable, Sequence

import wx

from imabraille.gui.arbol_secciones import ETIQUETA, ArbolSecciones
from imabraille.gui.geometria.dialogo_elemento import DialogoElemento
from imabraille.gui.geometria.recorrido_figura import RecorridoFigura
from imabraille.gui.graficas.controles import Campo, PanelLista, PanelPaso
from imabraille.i18n import _, traducir
from imabraille.nucleo.braille.tablas import Tabla, contenido_de
from imabraille.nucleo.funciones.definicion import GENERAL, ErrorDatos
from imabraille.nucleo.funciones.informe import Seccion
from imabraille.nucleo.geometria.estado import ESCALA, DatosPlano
from imabraille.nucleo.geometria.informe import redactar_figura


_IMPORTADA = 2  # lugar de la ventana de GeoGebra entre las escalas


class PanelPlano(PanelPaso):
    """Ejes, escala y tabla braille."""

    def __init__(self, padre: wx.Window, recorrido: RecorridoFigura) -> None:
        super().__init__(padre, recorrido)
        self.ejes = self.casilla(_("&Dibujar los ejes"))
        escalas = [_("ajustada a la página"), _("real, para medir con regla")]
        if recorrido.ventana_importada is not None:
            escalas.append(_("la ventana de GeoGebra"))
        self.escala = self.agregar(_("&Escala:"), wx.Choice, choices=escalas)
        self.mm = Campo(
            self, _("&Milímetros que mide 1 unidad:"), self._guardar, self._error)
        self.tabla = self.agregar(
            _("Tabla &braille e idioma del texto:"), wx.Choice, choices=[_(t.nombre) for t in Tabla])
        self.ejes.Bind(wx.EVT_CHECKBOX, lambda _e: self._guardar())
        self.escala.Bind(wx.EVT_CHOICE, self._cambiar_escala)
        self.tabla.Bind(wx.EVT_CHOICE, lambda _e: self._guardar())

    def entrar(self) -> wx.Window:
        plano = self.recorrido.plano
        self.ejes.SetValue(plano.ejes)
        self.escala.SetSelection(_IMPORTADA if plano.ventana is not None else int(plano.real))
        self.mm.poner(plano.mm_por_unidad)
        self.mm.mostrar(plano.real)
        self.tabla.SetSelection(list(Tabla).index(self.recorrido.tabla))
        return self.ejes

    def campos_con_clave(self) -> dict[str, Campo]:
        return {ESCALA: self.mm}

    def _guardar(self) -> None:
        escala = self.escala.GetSelection()
        self.recorrido.plano = DatosPlano(
            self.ejes.GetValue(), escala == 1, self.mm.texto.GetValue(),
            self.recorrido.ventana_importada if escala == _IMPORTADA else None)
        self.recorrido.tabla = list(Tabla)[self.tabla.GetSelection()]

    def _cambiar_escala(self, _evento: wx.CommandEvent) -> None:
        self._guardar()
        self.mm.mostrar(self.recorrido.plano.real)
        self.mm.mostrar_error("")

    def _error(self) -> str:
        try:
            self.recorrido.plano.leer_escala()
        except ErrorDatos as error:
            return error.errores[ESCALA]
        return ""


class _ListaElementos(PanelLista):
    """Lista de elementos de la que se pueden quitar."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoFigura, avisar: Callable[[str], None],
        botones: Sequence[tuple[str, Callable[[], None]]], vacia: str,
    ) -> None:
        super().__init__(padre, recorrido, avisar, _("Elementos de la &figura:"), botones, vacia)

    def textos(self) -> list[str]:
        return self.recorrido.textos()

    def elegido(self) -> int | None:
        return self.recorrido.elegido

    def elegir(self, indice: int) -> None:
        self.recorrido.elegido = indice

    def _eliminar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        nombre = self.recorrido.nombre(indice)
        if self._hacer(lambda: self.recorrido.eliminar(indice)):
            quedan = len(self.recorrido.elementos) or _("ninguno")
            self.avisar(_("Eliminado: {nombre}. Quedan: {quedan}.").format(
                nombre=nombre, quedan=quedan))

    def _hacer(self, accion: Callable[[], None]) -> bool:
        """Cambia la lista o, si no se puede, dice por qué."""
        try:
            accion()
        except ErrorDatos as error:
            self.avisar(error.errores[GENERAL])
            return False
        self.poner_lista()
        return True


class PanelElementos(_ListaElementos):
    """La lista de la figura. Cada elemento se escribe en un diálogo."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoFigura, abrir: Callable[..., DialogoElemento],
        avisar: Callable[[str], None],
    ) -> None:
        super().__init__(padre, recorrido, avisar, (
            (_("Añad&ir…"), self._anadir), (_("&Editar…"), self.editar), (_("E&liminar"), self._eliminar),
            (_("S&ubir"), lambda: self._mover(-1)), (_("&Bajar"), lambda: self._mover(1)),
        ), _("No hay ningún elemento. Use Añadir."))
        self._abrir = abrir

    def _anadir(self) -> None:
        self._escribir(None)

    def editar(self) -> None:
        indice = self.elegido_o_aviso()
        if indice is not None:
            self._escribir(indice)

    def _escribir(self, indice: int | None) -> None:
        with self._abrir(indice) as dialogo:
            hecho = dialogo.ShowModal() == wx.ID_OK
        self.lista.SetFocus()
        if hecho:
            self.poner_lista()
            nombre = self.recorrido.nombre(self.recorrido.elegido)
            aviso = _("Añadido: {nombre}.") if indice is None else _("Cambiado: {nombre}.")
            self.avisar(aviso.format(nombre=nombre))

    def _mover(self, pasos: int) -> None:
        indice = self.elegido_o_aviso()
        if indice is None:
            return
        nombre = self.recorrido.nombre(indice)
        if self._hacer(lambda: self.recorrido.mover(indice, pasos)):
            self.avisar(_("{nombre}: lugar {lugar} de {total}.").format(
                nombre=nombre, lugar=self.recorrido.elegido + 1, total=self.lista.GetCount()))


class PanelGeometria(_ListaElementos):
    """Elementos importados que comparten los ejes con las funciones: solo se pueden quitar."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoFigura, avisar: Callable[[str], None]
    ) -> None:
        super().__init__(
            padre, recorrido, avisar, ((_("E&liminar"), self._eliminar),),
            _("No queda ningún elemento."))

    def editar(self) -> None:
        self.avisar(_("Los elementos importados con funciones solo se pueden eliminar."))


class PanelPropiedades(PanelPaso):
    """Las medidas de la figura dibujada y sus avisos, como irán en la página de texto."""

    def __init__(
        self, padre: wx.Window, recorrido: RecorridoFigura, avisar: Callable[[str], None]
    ) -> None:
        super().__init__(padre, recorrido)
        self.arbol = self.agregar(
            _("Propiedades {teclas}:").format(teclas=ETIQUETA), ArbolSecciones, 1, avisar=avisar,
            todo=_("todas las propiedades"))

    def entrar(self) -> wx.Window:
        terminada = self.recorrido.terminada
        secciones = redactar_figura(terminada.dibujo, contenido_de(terminada.estado.tabla))
        if terminada.dibujo.avisos:
            avisos = tuple(map(traducir, terminada.dibujo.avisos))
            secciones = (Seccion(_("Avisos"), avisos), *secciones)
        self.arbol.poner([(seccion, ()) for seccion in secciones])
        return self.arbol
