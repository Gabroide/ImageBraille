"""Panel de regiones: lista de zonas cerradas y trama y nombre de la elegida."""

from collections.abc import Callable
from typing import TYPE_CHECKING

import wx

from imabraille.gui.teclas import es_intro
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.regiones.modelo import Region, Trama
from imabraille.nucleo.regiones.tramas import Texturas, asignar_tramas, enumerar

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_TRAMAS = (None, *Trama)


def texto_region(texturas: Texturas, posicion: int) -> str:
    """«Región 3: Francia, rayado horizontal, 42 cm², vecina de 2 y 5»."""
    region = texturas.regiones[posicion]
    area = region.area_cm2
    medida = f"{area:.0f}" if area >= 10 else f"{area:.1f}".replace(".", ",")
    partes = [
        region.nombre or _("sin nombre"), _(region.trama.value) if region.trama else _("sin trama"),
        _("{medida} cm²").format(medida=medida)]
    vecinas = texturas.vecinas[posicion]
    if vecinas:
        partes.append(_("vecina de {regiones}").format(
            regiones=traducir(enumerar([str(v + 1) for v in vecinas]))))
    if region.identificador in texturas.pequenas:
        partes.append(_("pequeña para una trama"))
    return _("Región {n}: {datos}").format(n=posicion + 1, datos=", ".join(partes))


class PanelRegiones(wx.Panel):
    """Cambia las tramas del proceso de la ventana y pide un cálculo nuevo."""

    def __init__(self, padre: wx.Window, ventana: "Ventana") -> None:
        super().__init__(padre, name=_("Panel de regiones"))
        self._ventana = ventana
        self._texturas = Texturas()  # las de la lista, en el mismo orden
        self._avisos: tuple[str, ...] = ()  # avisos ya anunciados

        caja = wx.StaticBoxSizer(wx.VERTICAL, self, _("Regiones"))
        contenedor = caja.GetStaticBox()
        caja.Add(wx.StaticText(contenedor, label=_("Lista de regiones:")), 0, wx.ALL, 2)
        self.lista = wx.ListBox(contenedor, size=(320, 110))
        caja.Add(self.lista, 1, wx.EXPAND | wx.ALL, 2)
        caja.Add(wx.StaticText(contenedor, label=_("Trama de la región:")), 0, wx.ALL, 2)
        self.trama = wx.Choice(
            contenedor, choices=[_(t.value).capitalize() if t else _("Ninguna") for t in _TRAMAS])
        caja.Add(self.trama, 0, wx.EXPAND | wx.ALL, 2)
        self._boton(caja, _("Quitar trama (Supr)"), self.quitar)
        self._boton(caja, _("Cambiar &nombre… (Entrar)"), self.renombrar)
        self._boton(caja, _("Asignar tramas automáticamente"), self.asignar)
        self.aviso = Aviso(contenedor)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(caja)

        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self._al_elegir())
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        self.lista.Bind(
            wx.EVT_CHAR_HOOK, lambda e: self.renombrar() if es_intro(e) else e.Skip())
        self.trama.Bind(wx.EVT_CHOICE, lambda _e: self._al_cambiar_trama())

    def _boton(
        self, caja: wx.StaticBoxSizer, etiqueta: str, accion: Callable[[], None]
    ) -> None:
        boton = wx.Button(caja.GetStaticBox(), label=etiqueta)
        boton.Bind(wx.EVT_BUTTON, lambda _e: accion())
        caja.Add(boton, 0, wx.EXPAND | wx.ALL, 2)

    def avisar(self, texto: str) -> None:
        """Muestra el texto en el panel y lo anuncia."""
        self.aviso.avisar("")  # un aviso repetido también se lee
        self.aviso.avisar(texto)
        self.aviso.Wrap(320)
        self._ventana.estado(texto)
        self.Layout()

    # Imagen y resultado.
    def empezar(self) -> None:
        """Hay otra imagen, o ninguna: vacía la lista hasta que termine el cálculo."""
        self._texturas, self._avisos = Texturas(), ()
        self.lista.Clear()
        self._al_elegir(desplazar=False)

    def mostrar(self, texturas: Texturas) -> None:
        """Pone en la lista las regiones del último cálculo, sin perder la elegida."""
        elegida, posicion = self._elegida(), self.lista.GetSelection()
        self._texturas = texturas
        self.lista.Set([texto_region(texturas, n) for n in range(len(texturas.regiones))])
        if elegida is not None:
            posicion = next(
                (n for n, r in enumerate(texturas.regiones)
                 if r.identificador == elegida.identificador), posicion)
        if posicion != wx.NOT_FOUND and texturas.regiones:
            self.lista.SetSelection(min(posicion, len(texturas.regiones) - 1))
        self._al_elegir(desplazar=False)
        if texturas.avisos != self._avisos:
            self._avisos = texturas.avisos
            self.avisar(
                _("Avisos de tramas: {n}. {avisos}").format(
                    n=len(texturas.avisos), avisos=" ".join(map(traducir, texturas.avisos)))
                if texturas.avisos else _("Ya no hay avisos de tramas."))

    def _elegida(self) -> Region | None:
        posicion = self.lista.GetSelection()
        return None if posicion == wx.NOT_FOUND else self._texturas.regiones[posicion]

    def _al_elegir(self, desplazar: bool = True) -> None:
        """Resalta en la vista la región elegida y pone su trama en el control."""
        region = self._elegida()
        self.trama.SetSelection(_TRAMAS.index(region.trama) if region else 0)
        self._ventana.vista.resaltar_region(region, desplazar)

    # Acciones.
    def _listo(self) -> bool:
        """Si se pueden cambiar las regiones; si no, dice por qué."""
        if self._ventana.proceso is None:
            self.avisar(_("No hay ninguna imagen. Ábrala con Control+O."))
        elif self._ventana.documento.editando is not None:
            self.avisar(_("En las imágenes de un documento no se usan tramas. Abra la imagen suelta."))
        elif not self._ventana.al_dia:
            self.avisar(_("El cálculo no ha terminado. Espere un momento y repita la acción."))
        elif not self._texturas.regiones:
            self.avisar(_("No hay regiones: ninguna línea del dibujo encierra una zona."))
        else:
            return True
        return False

    def _con_elegida(self) -> Region | None:
        """La región sobre la que actuar, o None tras avisar del motivo."""
        if not self._listo():
            return None
        region = self._elegida()
        if region is None:
            self.avisar(_("Elija antes una región de la lista."))
        return region

    def _al_cambiar_trama(self) -> None:
        region, trama = self._con_elegida(), _TRAMAS[self.trama.GetSelection()]
        if region is None:
            self._al_elegir(desplazar=False)
        elif trama is not region.trama:
            self._ventana.proceso.cambiar_region(region, trama=trama)
            self._ventana.recalcular()

    def quitar(self) -> None:
        """Deja la región elegida sin trama."""
        region = self._con_elegida()
        if region is None:
            return
        if region.trama is None:
            self.avisar(_("La región no tiene trama."))
            return
        self._ventana.proceso.cambiar_region(region, trama=None)
        self._ventana.recalcular()
        self.avisar(_("Trama quitada: {trama}.").format(trama=_(region.trama.value)))

    def renombrar(self) -> None:
        """Pide otro nombre; vacío, vuelve al del rótulo que haya dentro."""
        region = self._con_elegida()
        if region is None:
            return
        with wx.TextEntryDialog(
            self._ventana, _("Nombre de la región (vacío, el de su rótulo):"),
            _("Cambiar nombre"), region.nombre,
        ) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return
            nombre = " ".join(dialogo.GetValue().split())
        if nombre == region.nombre:
            return
        self._ventana.proceso.cambiar_region(region, nombre=nombre)
        self._ventana.recalcular()
        self.avisar(_("Nombre cambiado: {nombre}.").format(nombre=nombre) if nombre else _("Nombre automático."))

    def asignar(self) -> None:
        """Da una trama a las regiones que no la tienen, salvo a las pequeñas."""
        if not self._listo():
            return
        nuevas = asignar_tramas(self._texturas)
        for region in self._texturas.regiones:
            if region.identificador in nuevas:
                self._ventana.proceso.cambiar_region(region, trama=nuevas[region.identificador])
        if nuevas:
            self._ventana.recalcular()
        pequenas = sum(
            r.trama is None and r.identificador in self._texturas.pequenas
            for r in self._texturas.regiones)
        avisos = [_("Regiones con trama nueva: {n}.").format(n=len(nuevas))]
        if pequenas:
            avisos.append(_("Sin trama por ser pequeñas: {n}.").format(n=pequenas))
        self.avisar(" ".join(avisos))

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() == wx.WXK_DELETE and not evento.HasAnyModifiers():
            self.quitar()
        else:
            evento.Skip()
