"""Panel de rótulos: opciones de búsqueda, lista y acciones sobre el rótulo elegido."""

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import TYPE_CHECKING

import wx

from imabraille.gui.teclas import es_intro
from imabraille.gui.textos_rotulo import texto_rotulo
from imabraille.gui.voz import Aviso
from imabraille.i18n import _, traducir
from imabraille.nucleo.configuracion import OpcionesRotulos
from imabraille.nucleo.rotulos.modelo import Rotulo
from imabraille.nucleo.rotulos.ocr import (
    NO_INSTALADO,
    ErrorOcr,
    ReconocedorTexto,
    ReconocedorWindows,
    ayuda_idioma,
    idiomas_instalados,
    idiomas_ofrecidos,
    posicion_idioma,
)

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana


class PanelRotulos(wx.Panel):
    """Cambia los rótulos del proceso de la ventana y pide un cálculo nuevo."""

    def __init__(self, padre: wx.Window, ventana: "Ventana") -> None:
        super().__init__(padre, name=_("Panel de rótulos"))
        self._ventana = ventana
        self._buscando = False  # si el cálculo en curso busca rótulos
        self._al_abrir = False  # si esa búsqueda es la que se hace al abrir la imagen
        self._idiomas: list[tuple[str, str]] = []
        self._rotulos: tuple[Rotulo, ...] = ()  # los de la lista, en el mismo orden
        self._sin_sitio: tuple[str, ...] = ()  # avisos de claves ya anunciados
        self._motivo = ""  # por qué no se puede usar el OCR

        caja = wx.StaticBoxSizer(wx.VERTICAL, self, _("Rótulos"))
        contenedor = caja.GetStaticBox()
        self.buscar = wx.CheckBox(contenedor, label=_("&Buscar rótulos al abrir una imagen"))
        caja.Add(self.buscar, 0, wx.ALL, 2)
        caja.Add(wx.StaticText(contenedor, label=_("Idioma de los rótulos:")), 0, wx.ALL, 2)
        self.idioma = wx.Choice(contenedor)
        caja.Add(self.idioma, 0, wx.EXPAND | wx.ALL, 2)
        self.ahora = self._boton(caja, _("Buscar a&hora"), self.buscar_ahora)
        caja.Add(wx.StaticText(contenedor, label=_("Lista de rótulos:")), 0, wx.ALL, 2)
        self.lista = wx.ListBox(contenedor, size=(320, 110))
        caja.Add(self.lista, 1, wx.EXPAND | wx.ALL, 2)
        self.dibujar = wx.CheckBox(contenedor, label=_("Dibu&jar como líneas"))
        caja.Add(self.dibujar, 0, wx.ALL, 2)
        self._boton(caja, _("Editar texto… (Entrar)"), self.editar)
        self._boton(caja, _("Borrar rótulo (Supr)"), self.borrar)
        self._boton(caja, _("Añadir en la &posición marcada…"), self.anadir)
        self.aviso = Aviso(contenedor)
        caja.Add(self.aviso, 0, wx.EXPAND | wx.ALL, 2)
        self.SetSizer(caja)

        self.dibujar.Bind(wx.EVT_CHECKBOX, lambda _e: self._al_dibujar())
        self.lista.Bind(wx.EVT_LISTBOX, lambda _e: self._al_elegir())
        self.lista.Bind(wx.EVT_KEY_DOWN, self._tecla)
        self.lista.Bind(wx.EVT_CHAR_HOOK, lambda e: self.editar() if es_intro(e) else e.Skip())
        self.idioma.Bind(wx.EVT_CHOICE, lambda _e: self._comprobar_idioma())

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

    # Opciones.
    def poner_opciones(self, opciones: OpcionesRotulos) -> None:
        """Pone las opciones guardadas. Sin OCR quedan desactivadas, con su motivo."""
        try:
            instalados = idiomas_instalados()
        except ErrorOcr as error:
            instalados, self._motivo = {}, str(error)
        self._idiomas = idiomas_ofrecidos(instalados, opciones.idioma)
        self.idioma.Set([traducir(nombre) for _, nombre in self._idiomas])
        self.idioma.SetSelection(posicion_idioma(self._idiomas, opciones.idioma))
        self.buscar.SetValue(opciones.buscar)
        for control in (self.buscar, self.idioma, self.ahora):
            control.Enable(not self._motivo)
        if self._motivo:
            self.avisar(traducir(self._motivo))
        elif opciones.buscar:
            self._comprobar_idioma()

    def opciones(self) -> OpcionesRotulos:
        return OpcionesRotulos(
            self.buscar.GetValue(), self._idiomas[self.idioma.GetSelection()][0])

    def _comprobar_idioma(self) -> None:
        """Si el idioma elegido no está en Windows, explica cómo instalarlo."""
        idioma, nombre = self._idiomas[self.idioma.GetSelection()]
        if nombre.endswith(NO_INSTALADO):
            self.avisar(traducir(ayuda_idioma(idioma)))

    def reconocedor(self) -> ReconocedorTexto | None:
        """El que hay que usar al abrir una imagen, o None si no se buscan rótulos."""
        if self._motivo or not self.buscar.GetValue():
            return None
        return ReconocedorWindows(self.opciones().idioma)

    # Imagen y resultado.
    def empezar(self) -> None:
        """Hay otra imagen, o ninguna: vacía la lista hasta que termine el cálculo."""
        proceso = self._ventana.proceso
        self._buscando = self._al_abrir = proceso is not None and proceso.rotulos_pendientes
        self._rotulos = self._sin_sitio = ()
        self.lista.Clear()
        self.dibujar.SetValue(False)

    def mostrar(self) -> None:
        """Pone en la lista los rótulos del último cálculo y avisa si se acaban de buscar."""
        proceso = self._ventana.proceso
        self._rellenar()
        claves = self._aviso_claves()
        if not self._buscando:
            return self.avisar(claves) if claves else None
        self._buscando = False
        if self._al_abrir:
            self._al_abrir = False
            self._ventana.archivo.recordar_rotulos(proceso.rotulos)
        numero = len(proceso.rotulos)
        aviso = proceso.error_rotulos or (
            _("Rótulos: {n}. Revíselos en el panel de rótulos.").format(n=numero) if numero
            else _("No se ha encontrado ningún rótulo."))
        self.avisar(f"{aviso} {claves}".strip())

    def _aviso_claves(self) -> str:
        """Cuántas claves faltan en el dibujo, o nada si no ha cambiado desde el último aviso."""
        resultado = self._ventana.resultado
        avisos = resultado.avisos_claves if resultado is not None else ()
        if avisos == self._sin_sitio:
            return ""
        self._sin_sitio = avisos
        return (
            _("Avisos de claves: {n}. {aviso} Al imprimir se ven todos.").format(
                n=len(avisos), aviso=traducir(avisos[0])) if avisos
            else _("Todas las claves están en el dibujo."))

    def _rellenar(self) -> None:
        """Actualiza la lista sin perder el rótulo elegido ni la posición."""
        proceso, elegido = self._ventana.proceso, self._elegido()
        posicion = self.lista.GetSelection()
        self._rotulos = proceso.rotulos
        alto, ancho = proceso.imagen.shape[:2]
        self.lista.Set([texto_rotulo(r, ancho, alto) for r in self._rotulos])
        if elegido is not None:
            posicion = next(
                (n for n, r in enumerate(self._rotulos)
                 if r.identificador == elegido.identificador), posicion)
        if posicion != wx.NOT_FOUND and self._rotulos:
            self.lista.SetSelection(min(posicion, len(self._rotulos) - 1))
        self._al_elegir(desplazar=False)

    def _elegido(self) -> Rotulo | None:
        posicion = self.lista.GetSelection()
        return None if posicion == wx.NOT_FOUND else self._rotulos[posicion]

    def _al_elegir(self, desplazar: bool = True) -> None:
        """Resalta en la vista el rótulo elegido y pone al día la casilla."""
        rotulo = self._elegido()
        self.dibujar.SetValue(rotulo is not None and rotulo.como_lineas)
        self._ventana.vista.resaltar_zona(rotulo.rectangulo if rotulo else None, desplazar)

    # Acciones.
    def _listo(self) -> bool:
        """Si se pueden cambiar los rótulos; si no, dice por qué."""
        if self._ventana.proceso is None:
            self.avisar(_("No hay ninguna imagen. Ábrala con Control+O."))
        elif self._ventana.documento.editando is not None:
            self.avisar(_("En las imágenes de un documento no se usan rótulos. Abra la imagen suelta."))
        elif self._buscando:
            self.avisar(_("Se están buscando los rótulos. Espere a que termine."))
        else:
            return True
        return False

    def _con_elegido(self) -> Rotulo | None:
        """El rótulo sobre el que actuar, o None tras avisar del motivo."""
        if not self._listo():
            return None
        rotulo = self._elegido()
        if rotulo is None:
            self.avisar(_("Elija antes un rótulo de la lista."))
        return rotulo

    def _cambiar(self, rotulos: Iterable[Rotulo]) -> None:
        self._ventana.proceso.poner_rotulos(rotulos)
        self._rellenar()
        self._ventana.recalcular()

    def _sustituir(self, nuevo: Rotulo) -> None:
        self._cambiar(
            nuevo if r.identificador == nuevo.identificador else r for r in self._rotulos)

    def buscar_ahora(self) -> None:
        """Busca otra vez en la imagen abierta; conserva los rótulos escritos a mano."""
        if not self._listo():
            return
        self._buscando = True
        self._ventana.proceso.pedir_rotulos(ReconocedorWindows(self.opciones().idioma))
        self._ventana.recalcular()

    def editar(self) -> None:
        """Corrige el texto del rótulo elegido."""
        rotulo = self._con_elegido()
        if rotulo is None:
            return
        texto = self._pedir_texto(_("Editar rótulo"), rotulo.texto)
        if texto is not None and texto != rotulo.texto:
            self._sustituir(rotulo.con_texto(texto))
            self.avisar(_("Rótulo corregido: {texto}.").format(texto=texto))

    def borrar(self) -> None:
        """Quita el rótulo: lo que haya en su zona vuelve a detectarse como líneas."""
        rotulo = self._con_elegido()
        if rotulo is None:
            return
        self._cambiar(r for r in self._rotulos if r.identificador != rotulo.identificador)
        self.avisar(_("Rótulo borrado: {texto}. Su zona se vuelve a detectar como líneas.").format(
            texto=rotulo.texto))

    def anadir(self) -> None:
        """Añade un rótulo en la selección de la vista o, si no la hay, en el cursor."""
        if not self._listo():
            return
        zona = self._ventana.vista.zona_marcada()
        if zona is None:
            self.avisar(
                _("Marque antes la posición en la vista, dentro de la imagen: lleve allí el cursor "
                  "o seleccione la zona del texto con Mayúsculas y las flechas."))
            return
        texto = self._pedir_texto(_("Añadir rótulo"), "")
        if texto is None:
            return
        nuevo = Rotulo.crear(texto, zona)
        self._cambiar(
            [r for r in self._rotulos if r.identificador != nuevo.identificador] + [nuevo])
        self.avisar(_("Rótulo añadido: {texto}.").format(texto=texto))

    def _al_dibujar(self) -> None:
        rotulo, marcado = self._con_elegido(), self.dibujar.GetValue()
        if rotulo is None:
            self.dibujar.SetValue(False)
            return
        self._sustituir(replace(rotulo, como_lineas=marcado))

    def _pedir_texto(self, titulo: str, texto: str) -> str | None:
        """Texto escrito, sin blancos sobrantes; None si se cancela o queda vacío."""
        with wx.TextEntryDialog(self._ventana, _("Texto del rótulo:"), titulo, texto) as dialogo:
            if dialogo.ShowModal() != wx.ID_OK:
                return None
            escrito = " ".join(dialogo.GetValue().split())
        if not escrito:
            self.avisar(_("El texto está vacío: no se ha cambiado nada."))
        return escrito or None

    def _tecla(self, evento: wx.KeyEvent) -> None:
        if evento.GetKeyCode() == wx.WXK_DELETE and not evento.HasAnyModifiers():
            self.borrar()
        else:
            evento.Skip()
