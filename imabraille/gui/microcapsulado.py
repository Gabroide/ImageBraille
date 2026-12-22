"""Exportar para papel microcapsulado: diálogo de opciones y escritura del PDF."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import elegir_exportacion, mostrar_error
from imabraille.i18n import _, traducir
from imabraille.impresion.exportadores import Formato
from imabraille.impresion.microcapsulado import (
    OpcionesMicrocapsulado, exportar_microcapsulado, papel_para,
)
from imabraille.nucleo.ajustes_microcapsulado import AjustesMicrocapsulado, ModoRotulos
from imabraille.nucleo.braille.tablas import Tabla, tabla_de_idioma
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.documento_braille import PaginaBraille
from imabraille.nucleo.pagina import FORMATOS, Pagina

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana
    from imabraille.gui.ventana_dibujo import VentanaDibujo


def leer_grosor(texto: str) -> float:
    """Grosor escrito, con coma o punto. Lanza `ValueError`."""
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        raise ValueError(_("Escriba el grosor en milímetros, por ejemplo 1,5.")) from None


class DialogoMicrocapsulado(wx.Dialog):
    """Al aceptar, `ajustes` y `papel` tienen lo elegido."""

    def __init__(self, padre: wx.Window, ajustes: AjustesMicrocapsulado, papel: str) -> None:
        super().__init__(
            padre, title=_("Exportar para papel microcapsulado"),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.ajustes, self.papel = ajustes, papel
        caja = self._caja = wx.BoxSizer(wx.VERTICAL)
        # Cada etiqueta se crea justo antes de su control para que NVDA la lea.
        self._etiqueta(_("&Papel del PDF:"))
        self.elegir_papel = self._lista(list(FORMATOS), list(FORMATOS).index(papel))
        self._etiqueta(_("&Grosor de las líneas, de 0,5 a 2 mm:"))
        self.grosor = wx.TextCtrl(self, value=f"{ajustes.grosor_mm:g}".replace(".", ","))
        caja.Add(self.grosor, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        self._etiqueta(_("Texto de los &rótulos de la imagen:"))
        self.rotulos = self._lista(
            [_(modo.value) for modo in ModoRotulos], list(ModoRotulos).index(ajustes.rotulos))
        self.tinta = wx.CheckBox(
            self, label=_("&Texto en tinta en gris muy claro (puede hincharse algo)"))
        self.tinta.SetValue(ajustes.tinta)
        caja.Add(self.tinta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        recordatorio = _(
            "Imprima el PDF al 100 %, sin ajustarlo a la página. El papel necesita tóner o tinta con "
            "carbono: las impresoras láser suelen servir y muchas de inyección, no.")
        self._etiqueta(recordatorio).Wrap(440)
        botones = wx.StdDialogButtonSizer()
        aceptar = wx.Button(self, wx.ID_OK, _("Aceptar"))
        # Un texto suelto no recibe el foco: así se oye al llegar al botón.
        aceptar.SetToolTip(recordatorio)
        botones.AddButton(aceptar)
        botones.AddButton(wx.Button(self, wx.ID_CANCEL, _("Cancelar")))
        botones.Realize()
        caja.Add(botones, 0, wx.EXPAND | wx.ALL, 8)
        aceptar.SetDefault()
        self.Bind(wx.EVT_BUTTON, self._al_aceptar, id=wx.ID_OK)
        self.SetSizerAndFit(caja)
        self.CentreOnParent()
        self.elegir_papel.SetFocus()

    def _etiqueta(self, texto: str) -> wx.StaticText:
        etiqueta = wx.StaticText(self, label=texto)
        self._caja.Add(etiqueta, 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
        return etiqueta

    def _lista(self, opciones: list[str], elegida: int) -> wx.Choice:
        lista = wx.Choice(self, choices=opciones)
        lista.SetSelection(elegida)
        self._caja.Add(lista, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        return lista

    def _al_aceptar(self, _evento: wx.Event) -> None:
        try:
            self.ajustes = AjustesMicrocapsulado(
                leer_grosor(self.grosor.GetValue()),
                list(ModoRotulos)[self.rotulos.GetSelection()], self.tinta.GetValue())
        except ValueError as error:
            mostrar_error(self, _("Grosor no válido"), error)
            self.grosor.SetFocus()
            return
        self.papel = list(FORMATOS)[self.elegir_papel.GetSelection()]
        self.EndModal(wx.ID_OK)


def exportar_principal(ventana: "Ventana") -> None:
    """Exporta la imagen o el documento de la ventana principal."""
    if ventana.documento.visible:
        listas = ventana.documento.paginas_listas()
        if listas is None:
            return
        (paginas, estado), nombre = listas, ventana.archivo.nombre_salida
        pagina, tabla = estado.pagina, estado.tabla
    else:
        compuestas = ventana.salida.paginas_listas()
        if compuestas is None:
            return
        paginas, nombre, pagina = compuestas[0], ventana.archivo.nombre_salida, ventana.proceso.hoja
        tabla = tabla_de_idioma(ventana.rotulos.opciones().idioma)
    mensaje = _guardar(ventana, ventana, nombre, paginas, pagina, tabla)
    if mensaje:
        ventana.avisar(mensaje)


def exportar_dibujo(ventana: "VentanaDibujo", principal: "Ventana") -> None:
    """Exporta la gráfica, la figura o el gráfico estadístico, con sus páginas de texto."""
    paginas, _avisos = ventana.paginas()
    if not paginas:
        return
    estado = ventana.estado()
    mensaje = _guardar(ventana, principal, ventana.nombre, paginas, estado.pagina, estado.tabla)
    if mensaje:
        ventana.editor.voz.anunciar(mensaje)


def _guardar(
    padre: wx.Window, principal: "Ventana", nombre: str, paginas: Sequence[PaginaBraille],
    pagina: Pagina, tabla: Tabla,
) -> str:
    """Pide las opciones y la ruta y escribe el PDF. Mensaje que anunciar; vacío si no se guardó."""
    salida = principal.salida
    with DialogoMicrocapsulado(padre, salida.microcapsulado, papel_para(pagina)) as dialogo:
        principal.apariencia.preparar(dialogo)
        if dialogo.ShowModal() != wx.ID_OK:
            return ""
        salida.microcapsulado, papel = dialogo.ajustes, dialogo.papel
    principal.archivo.guardar_configuracion()
    destino = elegir_exportacion(
        padre, _("Exportar para papel microcapsulado"), nombre, (Formato.MICROCAPSULADO,))
    if destino is None:
        return ""
    try:
        with wx.BusyCursor():
            avisos = exportar_microcapsulado(
                paginas, OpcionesMicrocapsulado(pagina, papel, tabla, salida.microcapsulado),
                destino[0])
    except (ErrorTraduccion, OSError, ValueError) as error:
        mostrar_error(padre, _("No se pudo exportar para papel microcapsulado"), error)
        return ""
    return " ".join((
        _("PDF para papel microcapsulado guardado en {archivo}.").format(archivo=destino[0].name),
        *map(traducir, avisos)))
