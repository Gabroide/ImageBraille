"""Panel de elementos importados: capas y líneas de un dibujo, para mostrarlas u ocultarlas."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import wx

from imabraille.gui.voz import Aviso
from imabraille.i18n import _, ngettext, traducir
from imabraille.nucleo.filtros import OpcionesFiltro, motivo_descarte
from imabraille.nucleo.importacion.modelo import Importacion
from imabraille.nucleo.linea import Linea

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


@dataclass(frozen=True)
class FilaImportada:
    """Una capa, una línea (con `identificador`) o un aviso (sin capa)."""

    texto: str
    capa: str | None = None
    identificador: str | None = None
    visible: bool = True


def filas_importados(
    lineas: Sequence[Linea], importacion: Importacion, filtro: OpcionesFiltro, escala: float,
    manuales: dict[str, bool],
) -> list[FilaImportada]:
    """Avisos y, después, cada capa seguida de sus líneas, en el orden del dibujo."""
    filas = [
        FilaImportada(_("Aviso: {aviso}").format(aviso=traducir(aviso)))
        for aviso in importacion.avisos]
    capas: dict[str, list[Linea]] = {}
    for linea in lineas:
        capas.setdefault(linea.capa, []).append(linea)
    for capa, suyas in capas.items():
        visible = capa not in filtro.capas_ocultas
        filas.append(FilaImportada(
            _("{capa}: {lineas}, {estado}").format(
                capa=_("Capa {nombre}").format(nombre=capa) if capa else _("Sin capa"),
                lineas=ngettext("{n} línea", "{n} líneas", len(suyas)).format(n=len(suyas)),
                estado=_("visible") if visible else _("oculta")),
            capa, visible=visible))
        for linea in suyas:
            motivo = motivo_descarte(linea, filtro, escala, manuales)
            estado = _("visible")
            if motivo is not None:
                motivo = traducir(motivo)
                estado = _("oculta, {motivo}").format(motivo=motivo[0].lower() + motivo[1:])
            nombre = importacion.nombres.get(linea.identificador, linea.identificador)
            filas.append(FilaImportada(
                _("Línea {nombre}, {estado}").format(nombre=nombre, estado=estado),
                capa, linea.identificador, motivo is None))
    return filas


class PanelImportados(wx.Panel):
    """Solo se ve con un dibujo importado. Cambia lo que se ve y pide un cálculo nuevo."""

    def __init__(self, padre: wx.Window, ventana: "Ventana") -> None:
        super().__init__(padre, name=_("Panel de elementos importados"))
        self._ventana = ventana
        self._filas: list[FilaImportada] = []
        self._anterior: Importacion | None = None  # la que había antes de `empezar`
        self._anunciar = False  # si faltan por anunciar los avisos de la importación
        self.capas_ocultas: frozenset[str] = frozenset()

        caja = wx.StaticBoxSizer(wx.VERTICAL, self, _("Elementos importados"))
        contenedor = caja.GetStaticBox()
        caja.Add(wx.StaticText(contenedor, label=_("Lista de elementos importados:")), 0, wx.ALL, 2)
        self.lista = wx.ListBox(contenedor, size=(320, 110))
        caja.Add(self.lista, 1, wx.EXPAND | wx.ALL, 2)
        self._boton(caja, _("Mostrar u ocultar (Espacio)"), self.alternar)
        self.proponer = self._boton(caja, _("Poner las tramas de los rellenos"), self._proponer)
        self.tamano_real = wx.CheckBox(contenedor, label=_("Tamaño real"))
        caja.Add(self.tamano_real, 0, wx.ALL, 2)
        self.aviso = Aviso(contenedor)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(caja)

        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self._al_elegir())
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        self.tamano_real.Bind(wx.EVT_CHECKBOX, lambda _e: self._al_cambiar_tamano())

    def _boton(
        self, caja: wx.StaticBoxSizer, etiqueta: str, accion: Callable[[], None]
    ) -> wx.Button:
        boton = wx.Button(caja.GetStaticBox(), label=etiqueta)
        boton.Bind(wx.EVT_BUTTON, lambda _e: accion())
        caja.Add(boton, 0, wx.EXPAND | wx.ALL, 2)
        return boton

    def avisar(self, texto: str) -> None:
        """Muestra el texto en el panel y lo anuncia."""
        self.aviso.avisar("")  # un aviso repetido también se lee
        self.aviso.avisar(texto)
        self.aviso.Wrap(320)
        self._ventana.estado(texto)
        self.Layout()

    @property
    def _importacion(self) -> Importacion | None:
        proceso = self._ventana.proceso
        return None if proceso is None else proceso.importacion

    def con_capas(self, filtro: OpcionesFiltro) -> OpcionesFiltro:
        """El filtro con las capas ocultas en este panel."""
        return replace(filtro, capas_ocultas=self.capas_ocultas)

    # Dibujo y resultado.
    def empezar(self) -> None:
        """Hay otro dibujo, otro papel o ninguno: vacía la lista hasta que termine el cálculo."""
        importacion = self._importacion
        self._anunciar = importacion is not self._anterior
        self._anterior = importacion
        self._filas = []
        self.lista.Clear()
        self.aviso.avisar("")
        self.Show(importacion is not None)
        self.GetParent().Layout()
        if importacion is None:
            return
        proceso = self._ventana.proceso
        self.proponer.Enable(bool(importacion.regiones))
        self.tamano_real.Enable(importacion.mm_por_px is not None)
        if not self._anunciar and self.tamano_real.GetValue() and not proceso.tamano_real:
            self._avisar_tamano()
        self.tamano_real.SetValue(proceso.tamano_real)

    def mostrar(self, lineas: Sequence[Linea], filtro: OpcionesFiltro) -> None:
        """Pone en la lista el último resultado, sin perder la posición."""
        importacion = self._importacion
        if importacion is None:
            return
        posicion = self.lista.GetSelection()
        self._filas = filas_importados(
            lineas, importacion, filtro, self._ventana.proceso.encaje.mm_por_px,
            self._ventana.lineas.manuales)
        self.lista.Set([fila.texto for fila in self._filas])
        if posicion != wx.NOT_FOUND and self._filas:
            self.lista.SetSelection(min(posicion, len(self._filas) - 1))
        if self._anunciar and importacion.avisos:
            self.avisar(_("Avisos de la importación: {n}. {avisos}").format(
                n=len(importacion.avisos), avisos=" ".join(map(traducir, importacion.avisos))))
        self._anunciar = False

    def _elegida(self) -> FilaImportada | None:
        posicion = self.lista.GetSelection()
        return None if posicion == wx.NOT_FOUND else self._filas[posicion]

    def _al_elegir(self) -> None:
        """Resalta en la vista la línea elegida."""
        fila = self._elegida()
        self._ventana.resaltar_linea(fila.identificador if fila else None)

    # Acciones.
    def alternar(self) -> None:
        """Muestra u oculta la capa o la línea elegida."""
        fila = self._elegida()
        if fila is None or fila.capa is None:
            self.avisar(_("Elija antes una capa o una línea de la lista."))
            return
        if not self._ventana.al_dia:
            self.avisar(_("El cálculo no ha terminado. Espere un momento y repita la acción."))
            return
        if fila.identificador is not None:
            self._ventana.lineas.manuales[fila.identificador] = not fila.visible
        else:
            self.capas_ocultas ^= {fila.capa}
        self._ventana.recalcular()
        self.avisar(_("Elemento oculto.") if fila.visible else _("Elemento visible."))

    def _proponer(self) -> None:
        """Acepta las regiones propuestas, tras confirmar si hay otras elegidas."""
        proceso = self._ventana.proceso
        if proceso.elecciones and wx.MessageBox(
            _("Se sustituyen los nombres y las tramas que ya tienen las regiones. ¿Continuar?"),
            _("Confirmar"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self._ventana) != wx.YES:
            return
        proceso.proponer_regiones()
        self._ventana.recalcular()
        self.avisar(_("Rellenos convertidos en regiones: {n}. Revíselos en el panel de regiones.").format(
            n=len(proceso.elecciones)))

    def _al_cambiar_tamano(self) -> None:
        pedido = self.tamano_real.GetValue()
        if pedido and not self._importacion.cabe(self._ventana.proceso.pagina):
            self.tamano_real.SetValue(False)
            self._avisar_tamano()
        elif not self._ventana.cambiar_tamano(pedido):
            self.tamano_real.SetValue(not pedido)

    def _avisar_tamano(self) -> None:
        ancho, alto = self._importacion.tamano_mm
        self.avisar(_("A tamaño real mide {ancho:.0f} por {alto:.0f} mm y no cabe en el papel: "
                      "se ajusta a la página.").format(ancho=ancho, alto=alto))

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() == wx.WXK_SPACE and not evento.HasAnyModifiers():
            self.alternar()
        else:
            evento.Skip()
