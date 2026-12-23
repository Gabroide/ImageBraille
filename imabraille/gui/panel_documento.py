"""Panel de documento: lista de bloques, opciones de conversión y resumen."""

from collections.abc import Callable, Sequence
from typing import Any

import wx
import wx.lib.scrolledpanel as desplazable

from imabraille.gui.papel import ControlesPapel
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, ngettext
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.texto_matematico import en_tinta
from imabraille.nucleo.conversion_documento import AjustesImagen, EstadoDocumento
from imabraille.nucleo.filtros import PREAJUSTES
from imabraille.nucleo.lectura.modelo import (
    BloqueDocumento,
    Documento,
    Elemento_lista,
    Imagen,
    Titulo,
)

LARGO_MAX_TEXTO = 100


def texto_imagen(
    numero: int, imagen: Imagen, ajustes: AjustesImagen, puntos: int | None
) -> str:
    """«Imagen 3, incluida, preajuste Diagrama, 1240 puntos, texto alternativo: Mapa»."""
    alternativo = (
        _("texto alternativo: {texto}").format(texto=_recortar(imagen.texto_alternativo)) if imagen.texto_alternativo
        else _("sin texto alternativo")
    )
    if not ajustes.incluida:
        return _("Imagen {n}, omitida, {alternativo}").format(n=numero, alternativo=alternativo)
    opciones = (
        _("preajuste {nombre}").format(nombre=_(ajustes.preajuste)) if ajustes.preajuste
        else _("ajustes propios"))
    recuento = (
        _("puntos sin calcular") if puntos is None
        else ngettext("{n} punto", "{n} puntos", puntos).format(n=puntos))
    return _("Imagen {n}, incluida, {opciones}, {recuento}, {alternativo}").format(
        n=numero, opciones=opciones, recuento=recuento, alternativo=alternativo)


def texto_bloque(bloque: BloqueDocumento) -> str:
    """Fila de un título, párrafo o elemento de lista."""
    if isinstance(bloque, Titulo):
        return _("Título de nivel {nivel}: {texto}").format(
            nivel=bloque.nivel, texto=_recortar(bloque.texto))
    if isinstance(bloque, Elemento_lista):
        return _("Lista, nivel {nivel}: {texto}").format(
            nivel=bloque.nivel, texto=_recortar(bloque.texto))
    return _("Párrafo: {texto}").format(texto=_recortar(bloque.texto))


def _recortar(texto: str) -> str:
    texto = en_tinta(texto)
    return texto if len(texto) <= LARGO_MAX_TEXTO else f"{texto[:LARGO_MAX_TEXTO].rstrip()}…"


def filas_documento(
    documento: Documento, estado: EstadoDocumento, puntos: Callable[[int], int | None]
) -> list[tuple[str, int | None]]:
    """Texto de cada bloque y, si es una imagen, su posición entre las imágenes."""
    filas: list[tuple[str, int | None]] = []
    indice = 0
    for bloque in documento.bloques:
        if isinstance(bloque, Imagen):
            texto = texto_imagen(indice + 1, bloque, estado.imagenes[indice], puntos(indice))
            filas.append((texto, indice))
            indice += 1
        else:
            filas.append((texto_bloque(bloque), None))
    return filas


class PanelDocumento(desplazable.ScrolledPanel):
    """Muestra el documento y avisa de lo que pide el usuario."""

    def __init__(
        self,
        padre: wx.Window,
        al_alternar: Callable[[int], None],
        al_editar: Callable[[int], None],
        al_cambiar_opciones: Callable[[], None],
        al_convertir: Callable[[], None],
    ) -> None:
        super().__init__(padre, name=_("Documento"))
        self._filas: Sequence[tuple[str, int | None]] = ()
        self._al_alternar, self._al_editar = al_alternar, al_editar

        bloques = wx.BoxSizer(wx.VERTICAL)
        self.lista = self._agregar(
            bloques, 2, _("&Lista de bloques:"), wx.ListBox, size=(420, 200), name=_("Lista de bloques"))
        botones = wx.BoxSizer(wx.HORIZONTAL)
        for texto, accion in (
            (_("&Incluir u omitir imagen (Espacio)"), al_alternar),
            (_("A&brir imagen en el editor (Entrar)"), al_editar),
        ):
            boton = wx.Button(self, label=texto)
            boton.Bind(wx.EVT_BUTTON, lambda _e, a=accion: self._con_imagen(a))
            botones.Add(boton, 0, wx.ALL, 4)
        bloques.Add(botones)
        self.resumen = self._agregar(
            bloques, 1, _("&Resumen:"), wx.TextCtrl, size=(420, 100), name=_("Resumen"),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        self.aviso = Aviso(self)
        bloques.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 8)

        opciones = wx.BoxSizer(wx.VERTICAL)
        self.tabla = self._agregar(
            opciones, 0, _("Tabla &de braille:"), wx.Choice, choices=[_(t.nombre) for t in Tabla],
            name=_("Opciones del documento"))
        self.preajuste = self._agregar(
            opciones, 0, _("Preaju&ste de las imágenes:"), wx.Choice, choices=[_(n) for n in PREAJUSTES])
        for control in (self.tabla, self.preajuste):
            control.SetSelection(0)
            control.Bind(wx.EVT_CHOICE, lambda _e: al_cambiar_opciones())
        caja = wx.StaticBoxSizer(wx.VERTICAL, self, _("Papel"))
        self.papel = ControlesPapel(caja.GetStaticBox(), caja, al_cambiar_opciones)
        opciones.Add(caja, 0, wx.EXPAND | wx.ALL, 4)
        convertir = wx.Button(self, label=_("Con&vertir (F5)"))
        convertir.Bind(wx.EVT_BUTTON, lambda _e: al_convertir())
        opciones.Add(convertir, 0, wx.ALL, 4)

        contenido = wx.BoxSizer(wx.HORIZONTAL)
        contenido.Add(bloques, 1, wx.EXPAND | wx.ALL, 4)
        contenido.Add(opciones, 0, wx.EXPAND | wx.ALL, 4)
        self.SetSizer(contenido)
        self.SetupScrolling()
        self.zonas = (self.lista, self.resumen, self.tabla)
        self.lista.Bind(wx.EVT_CHAR_HOOK, self._tecla)
        self.lista.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: self._con_imagen(al_editar))

    def _agregar(
        self, disposicion: wx.Sizer, proporcion: int, texto: str, clase: type[wx.Window],
        **opciones: Any,
    ) -> Any:
        """Crea la etiqueta y, justo después, el control: NVDA necesita ese orden."""
        etiqueta = wx.StaticText(self, label=texto)
        control = clase(self, **opciones)
        disposicion.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 4)
        disposicion.Add(control, proporcion, wx.EXPAND | wx.ALL, 4)
        return control

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetModifiers() == wx.MOD_NONE and evento.GetKeyCode() == wx.WXK_SPACE:
            self._con_imagen(self._al_alternar)
        elif evento.GetModifiers() == wx.MOD_NONE and evento.GetKeyCode() in (
            wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER
        ):
            self._con_imagen(self._al_editar)
        else:
            evento.Skip()

    def _con_imagen(self, accion: Callable[[int], None]) -> None:
        """Aplica la acción a la imagen elegida, o avisa de que no lo es."""
        fila = self.lista.GetSelection()
        indice = None if fila == wx.NOT_FOUND else self._filas[fila][1]
        if indice is None:
            self.avisar(_("El bloque elegido no es una imagen."))
        else:
            accion(indice)

    def poner_filas(self, filas: Sequence[tuple[str, int | None]]) -> None:
        """Actualiza la lista. Solo cambia los textos distintos, para no perder la posición."""
        if len(filas) != len(self._filas):
            self.lista.Set([texto for texto, _ in filas])
        else:
            for posicion, (texto, _) in enumerate(filas):
                if texto != self._filas[posicion][0]:
                    elegida = self.lista.IsSelected(posicion)
                    self.lista.SetString(posicion, texto)
                    if elegida:
                        self.lista.SetSelection(posicion)
        self._filas = filas
        if filas and self.lista.GetSelection() == wx.NOT_FOUND:
            self.lista.SetSelection(0)

    def poner_documento(self, estado: EstadoDocumento) -> None:
        """Prepara el panel para otro documento."""
        self._filas = ()
        self.lista.Clear()
        self.tabla.SetSelection(list(Tabla).index(estado.tabla))
        self.preajuste.SetSelection(list(PREAJUSTES).index(estado.preajuste))
        self.papel.poner(estado.pagina)

    def avisar(self, texto: str) -> None:
        """Muestra el texto y lo lee el lector de pantalla."""
        self.aviso.avisar("")  # un aviso repetido también se vuelve a leer
        self.aviso.avisar(texto)
        self.Layout()
