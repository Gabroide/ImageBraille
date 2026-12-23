"""Búsqueda en la biblioteca: texto, filtros, lista de resultados y detalles de la elegida.

La usan la ventana de la biblioteca y el selector de material de las fichas.
"""

import io
from collections.abc import Callable, Sequence
from datetime import date

import wx

from imabraille.gui.aula.buscador import Buscador, Resultado
from imabraille.gui.aula.controles import Lista, agregar
from imabraille.gui.tarea import Tarea
from imabraille.gui.voz import Aviso
from imabraille.i18n import IDIOMAS, _, traducir
from imabraille.nucleo.biblioteca.almacen import Almacen
from imabraille.nucleo.biblioteca.busqueda import Filtros, Orden
from imabraille.nucleo.biblioteca.entrada import Entrada
from imabraille.nucleo.biblioteca.filas import describir_entrada, fila_entrada
from imabraille.nucleo.errores import anotar
from imabraille.nucleo.legibilidad.perfiles import NOMBRES

_ACTUALIZAR_MS = 60_000
_ALTO_MINIATURA = 190


class PanelBusqueda(wx.Panel):
    """`usar` se llama con Entrar en la lista y `borrar`, si lo hay, con Supr."""

    def __init__(
        self, padre: wx.Window, almacen: Almacen, usar: Callable[[], None],
        borrar: Callable[[], None] | None = None, solo_proyectos: bool = False,
    ) -> None:
        super().__init__(padre)
        self._almacen = almacen
        self.entradas: tuple[Entrada, ...] = ()
        self._repetir = False  # si se anuncia el recuento aunque no haya cambiado
        self._buscador = Buscador(
            almacen, self._mostrar, self._al_fallar, wx.CallAfter, solo_proyectos)
        self._miniaturas = Tarea(
            almacen.leer_miniatura, lambda: None, self._ver_miniatura,
            lambda _error: None, wx.CallAfter)
        caja = wx.BoxSizer(wx.VERTICAL)
        self.texto = agregar(
            self, caja, _("&Buscar:"), wx.TextCtrl, style=wx.TE_PROCESS_ENTER)
        self._crear_filtros(caja)
        self.aviso = Aviso(self)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 4)
        self.lista = Lista(self, caja, _("&Resultados:"), 170, usar, borrar)
        abajo = wx.BoxSizer(wx.HORIZONTAL)
        izquierda = wx.BoxSizer(wx.VERTICAL)
        self.detalles = agregar(
            self, izquierda, _("&Detalles:"), wx.TextCtrl, 1, size=(400, 150),
            style=wx.TE_MULTILINE | wx.TE_READONLY)
        abajo.Add(izquierda, 1, wx.EXPAND)
        # Solo para la vista: lo que hace falta saber está en los detalles.
        self.miniatura = wx.StaticBitmap(self, size=(_ALTO_MINIATURA, _ALTO_MINIATURA))
        abajo.Add(self.miniatura, 0, wx.ALL, 8)
        caja.Add(abajo, 1, wx.EXPAND)
        self.SetSizer(caja)
        self.texto.Bind(wx.EVT_TEXT, lambda _e: self.buscar())
        self.texto.Bind(wx.EVT_TEXT_ENTER, lambda _e: self.lista.control.SetFocus())
        self.lista.control.Bind(wx.EVT_LISTBOX, lambda _e: self._detallar())
        self._reloj = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, lambda _e: self.actualizar(anunciar=False), self._reloj)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._al_destruir)
        self._reloj.Start(_ACTUALIZAR_MS)
        self.buscar()

    def _crear_filtros(self, caja: wx.Sizer) -> None:
        """Una lista por filtro. Sin teclas de atajo: sus letras son de otros controles."""
        rejilla = wx.FlexGridSizer(4, 4, 8)
        for columna in (1, 3):
            rejilla.AddGrowableCol(columna, 1)
        # De cada lista, el valor que corresponde a cada línea; la primera es cualquiera.
        self._valores: dict[str, tuple[str, ...]] = {}
        self._filtros: dict[str, wx.Choice] = {}
        for campo, etiqueta, opciones in (
            ("asignatura", _("Asignatura:"), {}), ("curso", _("Curso:"), {}),
            ("tema", _("Tema:"), {}), ("etiqueta", _("Etiqueta:"), {}),
            ("idioma", _("Idioma:"), IDIOMAS), ("perfil", _("Perfil de lector:"), NOMBRES),
        ):
            self._filtros[campo] = self._lista(rejilla, etiqueta, self.buscar)
            self._poner_valores(campo, tuple(opciones), [_(n) for n in opciones.values()])
        self.orden = self._lista(rejilla, _("Orden:"), self.buscar)
        self.orden.Set([_(orden.value) for orden in Orden])
        self.orden.SetSelection(0)
        caja.Add(rejilla, 0, wx.EXPAND | wx.ALL, 4)

    def _lista(self, rejilla: wx.Sizer, texto: str, al_cambiar: Callable[[], None]) -> wx.Choice:
        rejilla.Add(wx.StaticText(self, label=texto), 0, wx.ALIGN_CENTER_VERTICAL)
        control = wx.Choice(self)
        control.Bind(wx.EVT_CHOICE, lambda _e: al_cambiar())
        rejilla.Add(control, 1, wx.EXPAND)
        return control

    def _valor(self, campo: str) -> str:
        lugar = self._filtros[campo].GetSelection()
        return self._valores[campo][lugar - 1] if lugar > 0 else ""

    def _poner_valores(
        self, campo: str, valores: tuple[str, ...], nombres: Sequence[str]
    ) -> None:
        """Cambia las opciones de un filtro, si son otras, y conserva la elegida."""
        elegido = self._valor(campo) if campo in self._valores else ""
        if elegido and elegido not in valores:
            valores, nombres = (*valores, elegido), [*nombres, elegido]
        if self._valores.get(campo) == valores:
            return
        self._valores[campo] = valores
        control = self._filtros[campo]
        control.Set([_("cualquiera"), *nombres])
        control.SetSelection(valores.index(elegido) + 1 if elegido else 0)

    # Búsqueda.
    @property
    def elegida(self) -> Entrada | None:
        """Entrada elegida en la lista."""
        lugar = self.lista.elegido
        return None if lugar is None else self.entradas[lugar]

    def buscar(self) -> None:
        """Busca lo escrito y anuncia cuántas entradas hay."""
        self._repetir = True
        self._pedir(False)

    def actualizar(self, anunciar: bool = True) -> None:
        """Lee otra vez la carpeta, por si otra persona la ha cambiado."""
        self._repetir |= anunciar
        self._pedir(True)

    def _pedir(self, leer_carpeta: bool) -> None:
        self._buscador.pedir(
            self.texto.GetValue(), Filtros(**{campo: self._valor(campo) for campo in self._filtros}),
            list(Orden)[self.orden.GetSelection()], leer_carpeta)

    def _mostrar(self, resultado: Resultado) -> None:
        if not self:  # una ventana ya destruida por wx vale False
            return
        for campo, valores in resultado.valores.items():
            self._poner_valores(campo, valores, valores)
        if resultado.entradas != self.entradas:
            anterior, lugar = self.elegida, self.lista.elegido or 0
            self.entradas = resultado.entradas
            ids = [entrada.id for entrada in self.entradas]
            if anterior is not None and anterior.id in ids:
                lugar = ids.index(anterior.id)
            hoy = date.today()
            self.lista.poner([traducir(fila_entrada(e, hoy)) for e in self.entradas], lugar)
            if self.elegida != anterior:
                self._detallar()
        self.avisar(resultado.aviso, self._repetir)
        self._repetir = False

    def _al_fallar(self, error: Exception) -> None:
        anotar("Error al buscar en la biblioteca", error)
        if self:
            self.avisar(error if isinstance(error, ValueError) else _(
                "No se puede buscar en la biblioteca. {error}").format(error=traducir(error)))

    def avisar(self, texto: object, repetir: bool = True) -> None:
        """Muestra un mensaje y lo anuncia; si es el mismo de antes, solo con `repetir`."""
        if repetir:
            self.aviso.avisar("")
        self.aviso.avisar(traducir(texto))
        self.Layout()

    # Detalles.
    def _detallar(self) -> None:
        entrada = self.elegida
        self.detalles.ChangeValue(
            "" if entrada is None else traducir(describir_entrada(entrada, date.today())))
        self.miniatura.SetBitmap(wx.NullBitmap)
        if entrada is None:
            self._miniaturas.cancelar()
        else:
            self._miniaturas.pedir(entrada)

    def _ver_miniatura(self, datos: bytes) -> None:
        if not self:
            return
        imagen = wx.Image(io.BytesIO(datos))
        if imagen.IsOk():
            alto = self.FromDIP(_ALTO_MINIATURA)
            ancho = max(1, round(imagen.Width * alto / imagen.Height))
            self.miniatura.SetBitmap(wx.Bitmap(imagen.Scale(ancho, alto, wx.IMAGE_QUALITY_HIGH)))
            self.Layout()

    def _al_destruir(self, evento: wx.WindowDestroyEvent) -> None:
        if evento.GetEventObject() is self:
            self._reloj.Stop()
            self._buscador.cancelar()
            self._miniaturas.cancelar()
        evento.Skip()
