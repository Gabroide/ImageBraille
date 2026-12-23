"""Ventana de tratamiento de textos: texto en tinta y braille, con conversión en ambos sentidos."""

from pathlib import Path
from typing import TYPE_CHECKING

import wx

from imabraille.gui.dialogos_archivo import (
    TIPOS_TEXTO,
    TIPOS_TEXTO_Y_BRAILLE,
    elegir_ruta,
    mostrar_error,
)
from imabraille.gui.dialogo_idioma import elegir_idioma
from imabraille.gui.menus import menu_accesibilidad, poner_menus
from imabraille.gui.modo_matematico import mostrar_formula
from imabraille.gui.panel_texto import (
    A_BRAILLE, A_TEXTO, PanelTexto, aviso_de_papel, recuento,
)
from imabraille.i18n import _, ngettext, traducir
from imabraille.impresion.exportadores import FORMATOS_TEXTO, leer_bra, leer_brf
from imabraille.nucleo.braille.tablas import Tabla
from imabraille.nucleo.braille.tratamiento import (
    contar,
    decodificar_texto,
    emparejar_tinta,
    lineas_a_paginas,
    lineas_a_texto,
    mensaje_avisos,
    paginas_a_lineas,
    paginas_a_tinta,
    signos_sin_traducir,
    texto_a_paginas,
)
from imabraille.nucleo.braille.traductor import ErrorTraduccion
from imabraille.nucleo.documento_braille import LineaBraille, PaginaTexto
from imabraille.nucleo.serializacion import escribir_seguro

if TYPE_CHECKING:
    from imabraille.gui.ventana import Ventana

_LECTORES = {".brf": leer_brf, ".bra": leer_bra}


class VentanaTexto(wx.Frame):
    """Usa la página, la apariencia y la impresora de la ventana principal."""

    def __init__(self, principal: "Ventana") -> None:
        super().__init__(principal, title=_("Tratamiento de textos - ImaBraille"), size=(1000, 700))
        # Las órdenes de esta ventana no deben llegar a la principal.
        self.SetExtraStyle(self.GetExtraStyle() | wx.WS_EX_BLOCK_EVENTS)
        self._principal = principal
        self._pagina = principal.pagina  # la de la última conversión o apertura
        self._ruta: Path | None = None
        self._nombre = "texto"
        # Líneas braille de la última conversión o apertura y su texto, para la copia en tinta.
        self._originales: tuple[list[LineaBraille], list[str]] = ([], [])
        self._maquetadas: list[PaginaTexto] = []  # las de esas líneas, si se conocen
        self.CreateStatusBar(2)
        self._crear_menus()

        self.panel = PanelTexto(self, self.convertir, self._contar)
        self.panel.tabla.SetSelection(list(Tabla).index(principal.archivo.idiomas.tabla))
        self.tinta, self.braille = self.panel.tinta, self.panel.braille
        self._avisar, self._ir_a_linea = self.panel.avisar, self.panel.ir_a_linea
        exterior = wx.BoxSizer(wx.VERTICAL)
        exterior.Add(self.panel, 1, wx.EXPAND)
        self.SetSizer(exterior)
        self.Bind(wx.EVT_CLOSE, self._al_cerrar)
        principal.apariencia.preparar(self)
        self._contar()
        self.tinta.SetFocus()

    def _crear_menus(self) -> None:
        principal = self._principal
        poner_menus(self, {
            _("&Archivo"): [
                (wx.ID_OPEN, _("&Abrir…\tCtrl+O"), lambda _e: self.abrir()),
                (wx.ID_SAVE, _("&Guardar texto\tCtrl+S"), lambda _e: self.guardar()),
                (wx.ID_SAVEAS, _("Guardar texto &como…\tCtrl+Shift+S"), lambda _e: self.guardar(True)),
                (wx.ID_ANY, _("&Exportar braille…\tCtrl+Shift+X"), lambda _e: self.exportar()),
                (wx.ID_ANY, _("Exportar copia en ti&nta…\tCtrl+Shift+E"),
                 lambda _e: self.exportar_copia()),
                None,
                (wx.ID_PRINT, _("&Imprimir braille…\tCtrl+P"), lambda _e: self.imprimir()),
                None,
                (wx.ID_CLOSE, _("Ce&rrar\tCtrl+W"), lambda _e: self.Close()),
            ],
            _("&Braille"): [
                (wx.ID_ANY, _("&Convertir\tF5"), lambda _e: self.convertir()),
                (wx.ID_ANY, _("Modo &matemático\tCtrl+Shift+M"), lambda _e: mostrar_formula(
                    self.panel, principal.apariencia, principal.pagina.caracteres_por_linea)),
                (wx.ID_ANY, _("&Ir a la página…\tCtrl+G"), lambda _e: self.ir_a_pagina()),
                (wx.ID_ANY, _("Cambiar de &área\tF6"), lambda _e: self.panel.cambiar_area()),
            ],
            _("A&ccesibilidad"): menu_accesibilidad(
                lambda: principal.elegir_apariencia(self), lambda: elegir_idioma(self, principal),
                lambda pasos: self._avisar(principal.apariencia.cambiar_letra(pasos))),
        })

    def _contar(self) -> None:
        """Líneas y caracteres de cada área en la barra de estado."""
        self.SetStatusText(
            _("Texto: {recuento}").format(recuento=recuento(self.tinta.GetValue())), 0)
        braille = self.braille.GetValue()
        paginas = -(-contar(braille)[0] // self._pagina.lineas_por_pagina)
        self.SetStatusText(_("Braille: {recuento}, {paginas}").format(
            recuento=recuento(braille),
            paginas=ngettext("{n} página", "{n} páginas", paginas).format(n=paginas)), 1)

    def _paginas(self) -> list[PaginaTexto]:
        """Páginas del área braille; ninguna, tras avisar, si está vacía o no es válida."""
        lineas = self.panel.lineas()
        if lineas is None:
            return []
        if self._maquetadas and lineas == self._originales[0]:
            return self._maquetadas  # al numerar se pueden repartir de nuevo
        paginas = lineas_a_paginas(
            lineas, self._pagina.lineas_por_pagina, emparejar_tinta(lineas, *self._originales))
        if not paginas:
            self._avisar(_("No hay braille. Escriba un texto y conviértalo con F5."))
        return paginas

    def _mostrar_paginas(self, paginas: list[PaginaTexto]) -> None:
        self._pagina = self._principal.pagina
        alto = self._pagina.lineas_por_pagina
        lineas = paginas_a_lineas(paginas, alto)
        self._originales, self._maquetadas = (lineas, paginas_a_tinta(paginas, alto)), paginas
        self.panel.poner_braille(lineas)
        self._contar()

    # Conversión.
    def convertir(self) -> None:
        """Convierte en el sentido elegido y deja el foco en el resultado."""
        a_braille = self.panel.sentido.GetSelection() == A_BRAILLE
        origen, destino = (self.tinta, self.braille) if a_braille else (self.braille, self.tinta)
        if not origen.GetValue().strip():
            self._avisar(
                _("No hay texto que convertir.") if a_braille
                else _("No hay braille que convertir."))
            return
        if destino.IsModified() and destino.GetValue() and wx.MessageBox(
            _("La conversión sustituye los cambios hechos a mano en el braille. ¿Continuar?")
            if a_braille else
            _("La conversión sustituye los cambios hechos a mano en el texto en tinta. ¿Continuar?"),
            _("Confirmar"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self,
        ) != wx.YES:
            return
        tabla = list(Tabla)[self.panel.tabla.GetSelection()]
        try:
            if a_braille:
                self._convertir_a_braille(tabla)
            else:
                self._convertir_a_texto(tabla)
        except ErrorTraduccion as error:
            mostrar_error(self, _("No se puede convertir"), error)

    def _convertir_a_braille(self, tabla: Tabla) -> None:
        pagina = self._principal.pagina
        paginas = texto_a_paginas(
            self.tinta.GetValue(), tabla, pagina.caracteres_por_linea, pagina.lineas_por_pagina)
        self._mostrar_paginas(paginas)
        self._ir_a_linea(self.braille, 0)
        self._avisar(_("Convertido a braille. Páginas: {n}.").format(n=len(paginas)))

    def _convertir_a_texto(self, tabla: Tabla) -> None:
        lineas = self.panel.lineas()
        if lineas is None:
            return
        texto = lineas_a_texto(lineas, tabla)
        self._originales, self._maquetadas = (lineas, texto.split("\n")), []
        self.tinta.ChangeValue(texto)
        self._contar()
        signos = signos_sin_traducir(texto)
        if signos:
            wx.MessageBox(
                traducir(mensaje_avisos(signos)), _("Signos sin traducir"), wx.OK | wx.ICON_WARNING, self)
        self._ir_a_linea(self.tinta, signos[0][0] - 1 if signos else 0)
        self._avisar(
            _("Convertido a texto. Signos sin traducir: {n}.").format(n=len(signos)) if signos
            else _("Convertido a texto. Signos sin traducir: ninguno."))

    def ir_a_pagina(self) -> None:
        """Pregunta el número de página y lleva el cursor a su primera línea."""
        alto = self._pagina.lineas_por_pagina
        total = -(-contar(self.braille.GetValue())[0] // alto)
        if not total:
            self._avisar(_("No hay braille. Escriba un texto y conviértalo con F5."))
            return
        with wx.NumberEntryDialog(
            self, _("Ir a la página del braille"), _("Página, de 1 a {total}:").format(total=total),
            _("Ir a la página"), 1, 1, total,
        ) as dialogo:
            dialogo.FindWindow(wx.ID_OK).SetLabel(_("Aceptar"))
            dialogo.FindWindow(wx.ID_CANCEL).SetLabel(_("Cancelar"))
            self._principal.apariencia.preparar(dialogo)
            if dialogo.ShowModal() != wx.ID_OK:
                return
            numero = dialogo.GetValue()
        self._ir_a_linea(self.braille, (numero - 1) * alto)
        self._avisar(_("Página {n} de {total}.").format(n=numero, total=total))

    # Archivos.
    def abrir(self) -> None:
        """Abre un texto en el área de tinta, o un BRF o BRA en la de braille."""
        if not self.confirmar_cambios():
            return
        ruta = elegir_ruta(self, _("Abrir texto o braille"), TIPOS_TEXTO_Y_BRAILLE)
        if ruta is None:
            return
        lector = _LECTORES.get(ruta.suffix.lower())
        try:
            datos = ruta.read_bytes()
            paginas = lector(datos) if lector else []
        except (OSError, ValueError) as error:
            mostrar_error(self, _("No se puede abrir el archivo"), error)
            return
        self._nombre, self._ruta = ruta.stem, None if lector else ruta
        self.SetTitle(_("{archivo} - Tratamiento de textos - ImaBraille").format(archivo=ruta.name))
        self.tinta.ChangeValue("" if lector else decodificar_texto(datos))
        self._mostrar_paginas(paginas)
        self.panel.sentido.SetSelection(A_TEXTO if lector else A_BRAILLE)
        self._ir_a_linea(self.braille if lector else self.tinta, 0)
        aviso = _("Abierto {archivo}. Sentido: {sentido}.").format(
            archivo=ruta.name, sentido=self.panel.sentido.GetStringSelection())
        self._avisar(f"{aviso} {aviso_de_papel(paginas, self._pagina)}".strip())

    def guardar(self, elegir: bool = False) -> bool:
        """Guarda el texto en tinta en UTF-8. True si quedó guardado."""
        ruta = self._ruta
        if ruta is None or elegir:
            ruta = elegir_ruta(self, _("Guardar texto"), TIPOS_TEXTO, f"{self._nombre}.txt")
            if ruta is None:
                return False
        try:
            escribir_seguro(ruta, self.tinta.GetValue().replace("\n", "\r\n").encode("utf-8"))
        except OSError as error:
            mostrar_error(self, _("No se pudo guardar el texto"), error)
            return False
        self._ruta, self._nombre = ruta, ruta.stem
        self.tinta.SetModified(False)
        self.SetTitle(_("{archivo} - Tratamiento de textos - ImaBraille").format(archivo=ruta.name))
        self._avisar(_("Texto guardado en {archivo}.").format(archivo=ruta.name))
        return True

    def exportar(self) -> bool:
        """Guarda el braille en el formato elegido. True si quedó guardado."""
        paginas = self._paginas()
        if not paginas:
            return False
        destino = self._principal.salida.exportar_paginas(
            self, _("Exportar braille"), self._nombre, paginas, self._pagina, FORMATOS_TEXTO,
            proyecto=self._ruta)
        if destino is None:
            return False
        self.braille.SetModified(False)
        self._avisar(_("Exportado a {archivo}. Páginas: {n}.").format(
            archivo=destino[0].name, n=destino[2]))
        return True

    def exportar_copia(self) -> None:
        """Guarda en PDF la copia en tinta del braille."""
        paginas = self._paginas()
        mensaje = paginas and self._principal.salida.guardar_copia(
            self, self._nombre, paginas, self._pagina)
        if mensaje:
            self._avisar(mensaje)

    def imprimir(self) -> None:
        """Imprime el braille con el diálogo común."""
        paginas = self._paginas()
        if paginas and self._principal.salida.imprimir_paginas(
            self, self._nombre, [paginas], self._pagina, [], proyecto=self._ruta
        ):
            self._avisar(_("Trabajo enviado."))

    def confirmar_cambios(self) -> bool:
        """Ofrece guardar lo escrito a mano en cada área. False si se cancela o no se guardó."""
        for area, pregunta, guardar in (
            (self.tinta, _("Hay cambios sin guardar en el texto en tinta. ¿Guardarlos?"), self.guardar),
            (self.braille, _("Hay cambios sin guardar en el braille. ¿Guardarlos?"), self.exportar),
        ):
            if not area.IsModified() or not area.GetValue():
                continue
            with wx.MessageDialog(
                self, pregunta, _("Cambios sin guardar"), wx.YES_NO | wx.CANCEL | wx.ICON_WARNING,
            ) as dialogo:
                dialogo.SetYesNoCancelLabels(_("&Guardar"), _("&No guardar"), _("&Cancelar"))
                respuesta = dialogo.ShowModal()
            if respuesta == wx.ID_CANCEL or respuesta == wx.ID_YES and not guardar():
                return False
        return True

    def _al_cerrar(self, evento: wx.CloseEvent) -> None:
        if evento.CanVeto() and not self.confirmar_cambios():
            evento.Veto()
            return
        self.Destroy()
