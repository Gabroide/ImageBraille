"""Diálogo «Apariencia» del menú Accesibilidad, con vista previa."""

from typing import Any

import numpy as np
import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.apariencia import GestorApariencia, contraste_alto
from imabraille.gui.selector_color import SelectorColor
from imabraille.gui.vista import Vista
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.apariencia import (
    GROSOR_MAX,
    GROSOR_MIN,
    LETRA_MAX,
    LETRA_MIN,
    PASO_LETRA,
    PASO_PUNTO,
    PUNTO_MAX,
    PUNTO_MIN,
    TIPOS_LETRA,
    Apariencia,
    EstiloFoco,
    Tema,
    avisos_contraste,
)
from imabraille.nucleo.conversion import Conversion
from imabraille.nucleo.imagen import Encaje
from imabraille.nucleo.malla import MallaPuntos
from imabraille.nucleo.pagina import Pagina

_LETRAS = list(range(LETRA_MIN, LETRA_MAX + 1, PASO_LETRA))
_PUNTOS = list(range(PUNTO_MIN, PUNTO_MAX + 1, PASO_PUNTO))
_LETRA_UNA_COLUMNA = 150


def elegir_apariencia(padre: wx.Window, gestor: GestorApariencia) -> bool:
    """Muestra el diálogo. Si se cancela, vuelve a la apariencia anterior y devuelve False."""
    anterior = gestor.actual
    with DialogoApariencia(padre, gestor) as dialogo:
        aceptado = dialogo.ShowModal() == wx.ID_OK
    if not aceptado:
        gestor.poner(anterior)
    return aceptado


class DialogoApariencia(wx.Dialog):
    """Cada cambio se ve al momento en todo el programa."""

    def __init__(self, padre: wx.Window, gestor: GestorApariencia) -> None:
        super().__init__(padre, title=_("Apariencia"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._gestor = gestor
        self._tipos = [t for t in TIPOS_LETRA if not t or wx.FontEnumerator.IsValidFacename(t)]
        self._cuerpo = desplazable.ScrolledPanel(self)
        self._partes = wx.BoxSizer(wx.HORIZONTAL)
        self._columna = wx.FlexGridSizer(2, 4, 8)
        self._partes.Add(self._columna, 0, wx.ALL, 8)
        self._crear_controles()
        self._partes.Add(self._crear_muestra(), 1, wx.EXPAND | wx.ALL, 8)
        self._cuerpo.SetSizer(self._partes)

        self.aviso = Aviso(self)
        restablecer = wx.Button(self, label=_("&Restablecer"))
        restablecer.Bind(wx.EVT_BUTTON, self._restablecer)
        botones = wx.StdDialogButtonSizer()
        botones.AddButton(wx.Button(self, wx.ID_OK, _("Aceptar")))
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        principal = wx.BoxSizer(wx.VERTICAL)
        principal.Add(self._cuerpo, 1, wx.EXPAND)
        principal.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)
        principal.Add(restablecer, 0, wx.LEFT, 8)
        principal.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizer(principal)

        self._mostrar(gestor.actual)
        self._cuerpo.SetupScrolling()
        gestor.preparar(self)
        self._al_dia()
        self.CentreOnParent()
        self.tema.SetFocus()

    # Construcción: cada etiqueta se crea justo antes de su control para que NVDA la lea.
    def _agregar(self, texto: str, clase: type[wx.Window], **opciones: Any) -> Any:
        self._etiqueta(texto)
        control = clase(self._cuerpo, **opciones)
        self._columna.Add(control, 0, wx.EXPAND)
        return control

    def _etiqueta(self, texto: str) -> None:
        self._columna.Add(wx.StaticText(self._cuerpo, label=texto), 0, wx.ALIGN_CENTER_VERTICAL)

    def _lista(self, texto: str, opciones: list[str]) -> wx.Choice:
        control = self._agregar(texto, wx.Choice, choices=opciones)
        control.Bind(wx.EVT_CHOICE, self._cambio)
        return control

    def _numero(self, texto: str, minimo: int, maximo: int, paso: int = 1) -> wx.SpinCtrl:
        control = self._agregar(texto, wx.SpinCtrl, min=minimo, max=maximo)
        control.SetIncrement(paso)
        control.Bind(wx.EVT_SPINCTRL, self._cambio)
        return control

    def _color(self, texto: str, nombre: str, sin_color: str = _("el del tema")) -> SelectorColor:
        self._etiqueta(texto)
        selector = SelectorColor(self._cuerpo, nombre, sin_color, self._cambio)
        fila = wx.BoxSizer(wx.HORIZONTAL)
        fila.Add(selector.lista, 1)
        fila.Add(selector.boton, 0)
        self._columna.Add(fila, 0, wx.EXPAND)
        return selector

    def _crear_controles(self) -> None:
        self.tema = self._lista(_("&Tema:"), [_(t.value) for t in Tema])
        self.letra = self._lista(_("Tamaño de &letra:"), [f"{p} %" for p in _LETRAS])
        self.tipo = self._lista(_("Ti&po de letra:"), [t or _("la del sistema") for t in self._tipos])
        self.grosor = self._numero(_("&Grosor del foco (2 a 8 píxeles):"), GROSOR_MIN, GROSOR_MAX)
        self.estilo = self._lista(_("&Estilo del foco:"), [_(e.value) for e in EstiloFoco])
        self.color_foco = self._color(_("Color del &foco:"), _("el foco"))
        self.punto = self._lista(_("Tamaño de los p&untos:"), [f"{p} %" for p in _PUNTOS])
        self.color_puntos = self._color(_("Color de los pu&ntos:"), _("los puntos"))
        self.color_imagen = self._color(
            _("Color de la &imagen de fondo:"), _("la imagen de fondo"), _("los originales"))
        self.opacidad = self._numero(_("&Opacidad de la imagen (0 a 100 %):"), 0, 100, 10)
        self.color_cursor = self._color(_("Color del &cursor:"), _("el cursor"))
        self.color_seleccion = self._color(_("Color de la &selección:"), _("la selección"))
        self.anuncios = self._lista(_("&Anuncios del editor:"), [_("detallados"), _("breves")])

    def _crear_muestra(self) -> wx.Sizer:
        """Texto, botón con el foco dibujado, lista y puntos, con la apariencia elegida."""
        caja = wx.StaticBoxSizer(wx.VERTICAL, self._cuerpo, _("Vista previa"))
        padre = caja.GetStaticBox()
        caja.Add(wx.StaticText(padre, label=_("Texto de ejemplo")), 0, wx.ALL, 8)
        self._boton = wx.Button(padre, label=_("Botón de ejemplo con el foco"))
        caja.Add(self._boton, 0)
        caja.Add(wx.StaticText(padre, label=_("Lista de ejemplo:")), 0, wx.ALL, 8)
        lista = wx.ListBox(
            padre, choices=[_("Línea 1, horizontal"), _("Línea 2, curva"), _("Línea 3, vertical")], size=(200, 64))
        lista.SetSelection(0)
        caja.Add(lista, 0, wx.EXPAND)
        caja.Add(wx.StaticText(padre, label=_("Puntos, cursor y selección:")), 0, wx.ALL, 8)
        puntos = Vista(padre)
        puntos.SetName(_("Muestra de puntos"))
        puntos.SetMinSize((260, 130))
        puntos.DisableFocusFromKeyboard()  # solo es un dibujo: retendría el tabulador
        _dibujar_muestra(puntos)
        caja.Add(puntos, 1, wx.EXPAND)
        self._anillo = self._gestor.anillo(padre)
        return caja

    # Valores.
    def _mostrar(self, apariencia: Apariencia) -> None:
        """Pone los valores en los controles."""
        self.tema.SetSelection(list(Tema).index(apariencia.tema))
        self.letra.SetSelection(_LETRAS.index(apariencia.letra_pct))
        instalada = apariencia.tipo_letra in self._tipos
        self.tipo.SetSelection(self._tipos.index(apariencia.tipo_letra) if instalada else 0)
        self.grosor.SetValue(apariencia.foco_grosor)
        self.estilo.SetSelection(list(EstiloFoco).index(apariencia.foco_estilo))
        self.color_foco.poner(apariencia.foco_color)
        self.punto.SetSelection(_PUNTOS.index(apariencia.punto_pct))
        self.color_puntos.poner(apariencia.puntos_color)
        self.color_imagen.poner(apariencia.imagen_color)
        self.opacidad.SetValue(apariencia.imagen_opacidad)
        self.color_cursor.poner(apariencia.cursor_color)
        self.color_seleccion.poner(apariencia.seleccion_color)
        self.anuncios.SetSelection(int(apariencia.anuncios_breves))

    def elegida(self) -> Apariencia:
        """Apariencia que indican los controles."""
        return Apariencia(
            tema=list(Tema)[self.tema.GetSelection()],
            letra_pct=_LETRAS[self.letra.GetSelection()],
            tipo_letra=self._tipos[self.tipo.GetSelection()],
            foco_grosor=self.grosor.GetValue(),
            foco_estilo=list(EstiloFoco)[self.estilo.GetSelection()],
            foco_color=self.color_foco.valor(),
            punto_pct=_PUNTOS[self.punto.GetSelection()],
            puntos_color=self.color_puntos.valor(),
            imagen_color=self.color_imagen.valor(),
            cursor_color=self.color_cursor.valor(),
            seleccion_color=self.color_seleccion.valor(),
            imagen_opacidad=self.opacidad.GetValue(),
            anuncios_breves=self.anuncios.GetSelection() == 1,
        )

    def _cambio(self, _evento: wx.CommandEvent | None = None) -> None:
        self._gestor.poner(self.elegida())
        self._al_dia()

    def _restablecer(self, _evento: wx.CommandEvent) -> None:
        self._mostrar(Apariencia())
        self._cambio()

    def _al_dia(self) -> None:
        """Foco de la muestra y avisos de contraste y de lo que no se puede aplicar."""
        self._gestor.configurar(self._anillo)
        self._anillo.rodear(self._boton)
        apariencia = self._gestor.actual
        avisos = [] if contraste_alto() else [
            traducir(a) for a in avisos_contraste(self._gestor.paleta(apariencia))]
        limitacion = self._gestor.limitaciones(apariencia)
        self.aviso.avisar("\n".join(avisos + ([limitacion] if limitacion else [])))
        # Con letra grande, todo en una columna: así la etiqueta no se aleja de su control.
        grande = apariencia.letra_pct >= _LETRA_UNA_COLUMNA
        self._columna.SetCols(1 if grande else 2)
        self._partes.SetOrientation(wx.VERTICAL if grande else wx.HORIZONTAL)
        self._gestor.ajustar_tamano(self)


def _dibujar_muestra(vista: Vista) -> None:
    """Imagen pequeña con una línea, sus puntos, el cursor y una selección."""
    imagen = np.full((120, 250, 3), 255, dtype=np.uint8)
    imagen[56:64, 20:230] = (160, 60, 0)
    imagen[20:100, 121:129] = (0, 0, 190)
    malla = MallaPuntos(Pagina.desde_formato("A4", distancia_mm=2.5))
    for columna in range(2, 23):
        malla.poner(6, columna)
    for fila in range(2, 11):
        malla.poner(fila, 12)
    encaje = Encaje(0.25, 0.0, 0.0)
    vista.ver_imagen = True
    vista.poner_imagen(imagen, encaje)
    vista.poner_resultado(malla, Conversion(malla, {}, ()), encaje)
    vista.cursor = (6, 5)
    vista.seleccion = ((3, 10), (9, 14))
    vista.Bind(wx.EVT_SIZE, lambda e: (e.Skip(), vista.ajustar()))
